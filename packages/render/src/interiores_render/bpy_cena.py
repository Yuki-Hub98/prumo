"""Script do Blender: lê ``cena.json`` e gera os renders e o ``.glb``.

Roda **dentro do Blender** (Python embutido): só stdlib + ``bpy``. Nenhuma regra
de negócio aqui (CLAUDE.md §2.4): a geometria já vem pronta do orquestrador.

Uso: ``blender --background --factory-startup --python bpy_cena.py -- cena.json pasta``
"""

import json
import math
import sys
from pathlib import Path

import bpy  # type: ignore[import-not-found]
from mathutils import Vector  # type: ignore[import-not-found]

MM = 0.001


def _cor(hexa):
    h = hexa.lstrip("#")
    srgb = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    # hexadecimal está em sRGB; o Blender trabalha em linear
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb] + [1.0]


def limpar():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def _tom(cor, fator):
    """Mesma cor, mais clara (fator > 1) ou mais escura (< 1), em linear."""
    return [min(c * fator, 1.0) for c in cor[:3]] + [1.0]


TABUA_LARGURA, TABUA_COMPRIMENTO = 0.19, 1.2
"""Piso de madeira: tábuas de 19 cm × 1,2 m, juntas alternadas (meia tábua)."""


def _no_math(nos, links, operacao, a, b=None):
    no = nos.new("ShaderNodeMath")
    no.operation = operacao
    for k, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, int | float):
            no.inputs[k].default_value = v
        else:
            links.new(v, no.inputs[k])
    return no.outputs[0]


def _madeira(
    nos, links, coord, bsdf, cor, tabuas, comprimento=TABUA_COMPRIMENTO, largura=TABUA_LARGURA,
    fresta_mm=1.2, mancha=0.1, rugosidade=None,
):  # fmt: skip
    """Madeira procedural: cada tábua com tom e veio próprios (sorteio pelo índice da tábua),
    veio alongado na direção da tábua, frestas finas entre elas e brilho irregular.
    Móveis (``tabuas=False``) usam uma tábua só: veio contínuo, sem frestas."""
    m = _no_math
    xyz = nos.new("ShaderNodeSeparateXYZ")
    links.new(coord, xyz.inputs["Vector"])
    x, y = xyz.outputs["X"], xyz.outputs["Y"]
    if tabuas:
        fileira = m(nos, links, "FLOOR", m(nos, links, "DIVIDE", y, largura))
        impar = m(nos, links, "FLOORED_MODULO", fileira, 2.0)
        meia = m(nos, links, "MULTIPLY", m(nos, links, "SUBTRACT", 1.0, impar), 0.5)
        coluna = m(
            nos,
            links,
            "FLOOR",
            m(nos, links, "ADD", m(nos, links, "DIVIDE", x, comprimento), meia),
        )
        indice = nos.new("ShaderNodeCombineXYZ")
        links.new(coluna, indice.inputs["X"])
        links.new(fileira, indice.inputs["Y"])
        sorteio = nos.new("ShaderNodeTexWhiteNoise")
        sorteio.noise_dimensions = "3D"
        links.new(indice.outputs["Vector"], sorteio.inputs["Vector"])
        acaso = sorteio.outputs["Value"]
    else:
        acaso = None
    # veio: ondas com ruído, esticadas ao longo do x (a tábua), deslocadas por tábua
    esticar = nos.new("ShaderNodeMapping")
    esticar.inputs["Scale"].default_value = (0.12, 1.0, 1.0)
    links.new(coord, esticar.inputs["Vector"])
    if acaso is not None:
        desloca = nos.new("ShaderNodeVectorMath")
        desloca.operation = "ADD"
        links.new(esticar.outputs["Vector"], desloca.inputs[0])
        links.new(acaso, desloca.inputs[1])  # escalar vira (v, v, v): veio muda por tábua
        base_veio = desloca.outputs["Vector"]
    else:
        base_veio = esticar.outputs["Vector"]
    veio = nos.new("ShaderNodeTexWave")
    veio.wave_type, veio.bands_direction = "BANDS", "Y"
    veio.inputs["Scale"].default_value = 7.0
    veio.inputs["Distortion"].default_value = 10.0
    veio.inputs["Detail"].default_value = 4.0
    veio.inputs["Detail Scale"].default_value = 1.2
    veio.inputs["Detail Roughness"].default_value = 0.6
    links.new(base_veio, veio.inputs["Vector"])
    fino = nos.new("ShaderNodeTexNoise")  # poros e fibras
    fino.inputs["Scale"].default_value = 300.0
    fino.inputs["Detail"].default_value = 4.0
    links.new(esticar.outputs["Vector"], fino.inputs["Vector"])
    # cor: tom da tábua (±10%) e veio escurecendo em linhas
    tom = nos.new("ShaderNodeMixRGB")
    tom.inputs["Color1"].default_value = _tom(cor, 0.98 - mancha)
    tom.inputs["Color2"].default_value = _tom(cor, 0.98 + mancha)
    if acaso is not None:
        links.new(acaso, tom.inputs["Fac"])
    else:
        tom.inputs["Fac"].default_value = 0.5
    linhas = nos.new("ShaderNodeMixRGB")
    linhas.blend_type = "MULTIPLY"
    linhas.inputs["Fac"].default_value = 0.35
    links.new(tom.outputs["Color"], linhas.inputs["Color1"])
    escuro = nos.new("ShaderNodeValToRGB")  # veio: claro com linhas mais escuras
    escuro.color_ramp.elements[0].color = (0.55, 0.5, 0.45, 1)
    escuro.color_ramp.elements[1].color = (1, 1, 1, 1)
    links.new(veio.outputs["Fac"], escuro.inputs["Fac"])
    links.new(escuro.outputs["Color"], linhas.inputs["Color2"])
    poros = nos.new("ShaderNodeMixRGB")
    poros.blend_type = "OVERLAY"
    poros.inputs["Fac"].default_value = 0.15
    links.new(linhas.outputs["Color"], poros.inputs["Color1"])
    links.new(fino.outputs["Color"], poros.inputs["Color2"])
    final = poros.outputs["Color"]
    altura = veio.outputs["Fac"]
    if tabuas and fresta_mm > 0:  # frestas finas e escuras entre as tábuas
        fresta = nos.new("ShaderNodeTexBrick")
        fresta.offset, fresta.offset_frequency = 0.5, 2
        fresta.inputs["Color1"].default_value = (1, 1, 1, 1)
        fresta.inputs["Color2"].default_value = (1, 1, 1, 1)
        fresta.inputs["Mortar"].default_value = (0, 0, 0, 1)
        fresta.inputs["Scale"].default_value = 1.0
        fresta.inputs["Mortar Size"].default_value = fresta_mm * MM / 2
        fresta.inputs["Mortar Smooth"].default_value = 0.3
        fresta.inputs["Brick Width"].default_value = comprimento
        fresta.inputs["Row Height"].default_value = largura
        links.new(coord, fresta.inputs["Vector"])
        junta = nos.new("ShaderNodeMixRGB")
        junta.blend_type = "MULTIPLY"
        junta.inputs["Fac"].default_value = 0.6
        links.new(final, junta.inputs["Color1"])
        links.new(fresta.outputs["Color"], junta.inputs["Color2"])
        final = junta.outputs["Color"]
        altura = fresta.outputs["Fac"]
    links.new(final, bsdf.inputs["Base Color"])
    # brilho irregular: verniz gasto aqui e ali
    brilho = nos.new("ShaderNodeMapRange")
    meio = 0.425 if rugosidade is None else max(rugosidade, 0.13)
    brilho.inputs["To Min"].default_value = meio - 0.125
    brilho.inputs["To Max"].default_value = meio + 0.125
    links.new(fino.outputs["Fac"], brilho.inputs["Value"])
    links.new(brilho.outputs["Result"], bsdf.inputs["Roughness"])
    relevo = nos.new("ShaderNodeBump")
    relevo.inputs["Strength"].default_value = 0.15
    relevo.inputs["Distance"].default_value = 0.002
    if tabuas:
        relevo.invert = True  # a fresta é funda
    links.new(altura, relevo.inputs["Height"])
    links.new(relevo.outputs["Normal"], bsdf.inputs["Normal"])


def _tijolo(nos, links, coord, bsdf, cor):
    """Tijolinho à vista: 19 × 5,7 cm com rejunte claro de 1 cm, em amarração, cada tijolo
    num tom e com relevo (o rejunte fica fundo). Projeção em caixa: vale nas quatro faces."""
    tijolo = nos.new("ShaderNodeTexBrick")
    tijolo.offset = 0.5
    tijolo.inputs["Color1"].default_value = _tom(cor, 1.08)
    tijolo.inputs["Color2"].default_value = _tom(cor, 0.85)
    tijolo.inputs["Mortar"].default_value = (0.78, 0.74, 0.68, 1.0)
    tijolo.inputs["Scale"].default_value = 1.0
    tijolo.inputs["Mortar Size"].default_value = 0.01
    tijolo.inputs["Bias"].default_value = 0.0
    tijolo.inputs["Brick Width"].default_value = 0.2
    tijolo.inputs["Row Height"].default_value = 0.067
    # a face vertical: x (ou y) ao longo do tijolo e z na altura da fiada
    separa = nos.new("ShaderNodeSeparateXYZ")
    links.new(coord, separa.inputs["Vector"])
    junta = nos.new("ShaderNodeCombineXYZ")
    soma = nos.new("ShaderNodeMath")
    soma.operation = "ADD"
    links.new(separa.outputs["X"], soma.inputs[0])
    links.new(separa.outputs["Y"], soma.inputs[1])
    links.new(soma.outputs["Value"], junta.inputs["X"])
    links.new(separa.outputs["Z"], junta.inputs["Y"])
    links.new(junta.outputs["Vector"], tijolo.inputs["Vector"])
    links.new(tijolo.outputs["Color"], bsdf.inputs["Base Color"])
    relevo = nos.new("ShaderNodeBump")
    relevo.inputs["Strength"].default_value = 0.35
    relevo.invert = True
    links.new(tijolo.outputs["Fac"], relevo.inputs["Height"])
    links.new(relevo.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.9


def _ondas(nos, links, coord, bsdf):
    """Revestimento 3D: ondas largas deitadas e irregulares, como areia soprada."""
    esticar = nos.new("ShaderNodeMapping")
    esticar.inputs["Scale"].default_value = (0.55, 0.0, 1.0)
    links.new(coord, esticar.inputs["Vector"])
    onda = nos.new("ShaderNodeTexWave")
    onda.wave_type, onda.bands_direction = "BANDS", "Z"
    onda.inputs["Scale"].default_value = 3.6
    onda.inputs["Distortion"].default_value = 5.0
    onda.inputs["Detail"].default_value = 0.0
    onda.inputs["Detail Scale"].default_value = 1.0
    links.new(esticar.outputs["Vector"], onda.inputs["Vector"])
    relevo = nos.new("ShaderNodeBump")
    relevo.inputs["Strength"].default_value = 1.0
    relevo.inputs["Distance"].default_value = 0.02
    links.new(onda.outputs["Fac"], relevo.inputs["Height"])
    links.new(relevo.outputs["Normal"], bsdf.inputs["Normal"])


def _coord_placa(nos, links, coord, p):
    """Coordenada (u, v) em metros no plano revestido, com a primeira peça na ``origem``: u ao
    longo do lado comprido da peça. Na parede, u corre na direção dela e v sobe."""
    m = _no_math
    xyz = nos.new("ShaderNodeSeparateXYZ")
    links.new(coord, xyz.inputs["Vector"])
    eixos = [xyz.outputs[k] for k in "XYZ"]
    dx, dy, dz = (
        m(nos, links, "SUBTRACT", e, o * MM) for e, o in zip(eixos, p["origem"], strict=True)
    )

    def girar(a, b, graus):
        cos, sen = math.cos(math.radians(graus)), math.sin(math.radians(graus))
        u = m(
            nos, links, "ADD", m(nos, links, "MULTIPLY", a, cos), m(nos, links, "MULTIPLY", b, sen)
        )
        v = m(
            nos, links, "ADD", m(nos, links, "MULTIPLY", a, -sen), m(nos, links, "MULTIPLY", b, cos)
        )
        return u, v

    if p["parede"] is None:
        u, v = dx, dy
    else:
        u, v = girar(dx, dy, p["parede"])[0], dz
    u, v = girar(u, v, p["angulo"])
    junto = nos.new("ShaderNodeCombineXYZ")
    links.new(u, junto.inputs["X"])
    links.new(v, junto.inputs["Y"])
    return junto.outputs["Vector"]


def _placa(nos, links, coord, bsdf, d, cor):
    """Piso, cerâmica e réguas de forro: o tamanho, o rejunte e o jeito de assentar vêm em
    ``d["placa"]`` (o visor da tela desenha a mesma coisa)."""
    p = d["placa"]
    plano = _coord_placa(nos, links, coord, p)
    bsdf.inputs["Roughness"].default_value = d["rugosidade"]
    if p["desenho"] == "tabua":
        _madeira(
            nos, links, plano, bsdf, cor, True, p["comprimento"] * MM, p["largura"] * MM,
            p["junta"], p["mancha"], d["rugosidade"],
        )  # fmt: skip
        return
    nuvem = nos.new("ShaderNodeTexNoise")  # manchas suaves dentro da peça
    nuvem.inputs["Scale"].default_value = 3.0 if p["desenho"] == "placa" else 1.4
    nuvem.inputs["Detail"].default_value = 2.0 if p["desenho"] == "placa" else 6.0
    links.new(plano, nuvem.inputs["Vector"])
    mistura = nos.new("ShaderNodeMixRGB")
    mistura.blend_type = "OVERLAY"
    links.new(nuvem.outputs["Fac"], mistura.inputs["Color2"])
    links.new(mistura.outputs["Color"], bsdf.inputs["Base Color"])
    if p["desenho"] == "liso":  # cimento queimado: sem peças, só as manchas
        mistura.inputs["Fac"].default_value = 0.55
        mistura.inputs["Color1"].default_value = cor
        return
    peca = nos.new("ShaderNodeTexBrick")
    peca.offset, peca.offset_frequency = p["desloca"], 2
    peca.inputs["Color1"].default_value = _tom(cor, 1 + p["mancha"])
    peca.inputs["Color2"].default_value = _tom(cor, 1 - p["mancha"])
    peca.inputs["Mortar"].default_value = _cor(p["cor_junta"])
    peca.inputs["Scale"].default_value = 1.0
    peca.inputs["Mortar Size"].default_value = p["junta"] * MM / 2  # metade de cada lado
    peca.inputs["Brick Width"].default_value = p["comprimento"] * MM
    peca.inputs["Row Height"].default_value = p["largura"] * MM
    links.new(plano, peca.inputs["Vector"])
    mistura.inputs["Fac"].default_value = 0.08
    links.new(peca.outputs["Color"], mistura.inputs["Color1"])
    # o rejunte é fosco e fundo
    fosco = nos.new("ShaderNodeMapRange")
    fosco.inputs["To Min"].default_value = d["rugosidade"]
    fosco.inputs["To Max"].default_value = 0.85
    links.new(peca.outputs["Fac"], fosco.inputs["Value"])
    links.new(fosco.outputs["Result"], bsdf.inputs["Roughness"])
    relevo = nos.new("ShaderNodeBump")
    relevo.inputs["Strength"].default_value = 0.3
    relevo.invert = True
    links.new(peca.outputs["Fac"], relevo.inputs["Height"])
    links.new(relevo.outputs["Normal"], bsdf.inputs["Normal"])


def _textura(mat, bsdf, d):
    """Textura procedural a partir da cor (a variação continua valendo):
    madeira, porcelanato, tecido ou pintura. Coordenadas do objeto, em metros."""
    nt, nos, links = mat.node_tree, mat.node_tree.nodes, mat.node_tree.links
    cor = _cor(d["cor"])
    coord = nos.new("ShaderNodeTexCoord").outputs["Object"]
    tipo = d["textura"]
    if tipo == "madeira":
        _madeira(nos, links, coord, bsdf, cor, d.get("tabuas", True))
    elif tipo == "placa":
        _placa(nos, links, coord, bsdf, d, cor)
    elif tipo == "porcelanato":
        placa = nos.new("ShaderNodeTexBrick")  # placas 60×60, rejunte fino
        placa.offset = 0.0
        variacao = nos.new("ShaderNodeTexNoise")
        variacao.inputs["Scale"].default_value = 3.0
        links.new(coord, variacao.inputs["Vector"])
        placa.inputs["Color1"].default_value = _tom(cor, 1.03)
        placa.inputs["Color2"].default_value = _tom(cor, 0.95)
        placa.inputs["Mortar"].default_value = _tom(cor, 0.7)
        placa.inputs["Scale"].default_value = 1.0
        placa.inputs["Mortar Size"].default_value = 0.002
        placa.inputs["Brick Width"].default_value = 0.6
        placa.inputs["Row Height"].default_value = 0.6
        links.new(coord, placa.inputs["Vector"])
        mistura = nos.new("ShaderNodeMixRGB")
        mistura.blend_type = "OVERLAY"
        mistura.inputs["Fac"].default_value = 0.08
        links.new(placa.outputs["Color"], mistura.inputs["Color1"])
        links.new(variacao.outputs["Color"], mistura.inputs["Color2"])
        links.new(mistura.outputs["Color"], bsdf.inputs["Base Color"])
        relevo = nos.new("ShaderNodeBump")
        relevo.inputs["Strength"].default_value = 0.3
        relevo.invert = True
        links.new(placa.outputs["Fac"], relevo.inputs["Height"])
        links.new(relevo.outputs["Normal"], bsdf.inputs["Normal"])
        # polido (espelhado) se a cena pedir; senão, o brilho comum do porcelanato
        polido = d.get("rugosidade", 0.6) < 0.2
        bsdf.inputs["Roughness"].default_value = d["rugosidade"] if polido else 0.22
    elif tipo == "tijolo":
        _tijolo(nos, links, coord, bsdf, cor)
    elif tipo == "ondas":
        _ondas(nos, links, coord, bsdf)
    elif tipo in ("tecido", "pintura"):
        grao = nos.new("ShaderNodeTexNoise")  # trama (tecido) ou rolo de tinta (pintura)
        grao.inputs["Scale"].default_value = 900.0 if tipo == "tecido" else 120.0
        grao.inputs["Detail"].default_value = 2.0
        links.new(coord, grao.inputs["Vector"])
        relevo = nos.new("ShaderNodeBump")
        relevo.inputs["Strength"].default_value = 0.25 if tipo == "tecido" else 0.04
        links.new(grao.outputs["Fac"], relevo.inputs["Height"])
        if tipo == "tecido":
            # rugas largas e suaves: tecido esticado demais parece plástico
            ruga = nos.new("ShaderNodeTexNoise")
            ruga.inputs["Scale"].default_value = 2.5
            ruga.inputs["Detail"].default_value = 3.0
            ruga.inputs["Distortion"].default_value = 0.6
            links.new(coord, ruga.inputs["Vector"])
            dobra = nos.new("ShaderNodeBump")
            dobra.inputs["Strength"].default_value = 0.7
            dobra.inputs["Distance"].default_value = 0.05
            links.new(ruga.outputs["Fac"], dobra.inputs["Height"])
            links.new(dobra.outputs["Normal"], relevo.inputs["Normal"])
            bsdf.inputs["Sheen Weight"].default_value = 0.5  # brilho aveludado do tecido
            bsdf.inputs["Sheen Roughness"].default_value = 0.6
        links.new(relevo.outputs["Normal"], bsdf.inputs["Normal"])
    del nt


def materiais(defs):
    criados = {}
    for nome, d in defs.items():
        mat = bpy.data.materials.new(nome)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = _cor(d["cor"])
        bsdf.inputs["Roughness"].default_value = d.get("rugosidade", 0.6)
        if d.get("textura"):
            _textura(mat, bsdf, d)
        if d.get("emissao"):  # luminária acesa
            bsdf.inputs["Emission Color"].default_value = _cor(d["cor"])
            bsdf.inputs["Emission Strength"].default_value = d["emissao"]
        if d.get("metal"):
            bsdf.inputs["Metallic"].default_value = 1.0
        if d.get("vidro"):
            bsdf.inputs["Transmission Weight"].default_value = 1.0
            bsdf.inputs["Roughness"].default_value = 0.02
            bsdf.inputs["IOR"].default_value = 1.45
        criados[nome] = mat
    return criados


def cor_lisa(mats):
    """Para o .glb: a textura procedural (madeira, tecido...) não sai no glTF e o material
    ficaria branco; depois dos PNG, a cor base volta a ser a cor lisa da variação."""
    for mat in mats.values():
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf is None:
            continue
        for entrada in ("Base Color", "Normal"):
            for ligacao in list(bsdf.inputs[entrada].links):
                mat.node_tree.links.remove(ligacao)


def _objeto(nome, verts, faces, material):
    malha = bpy.data.meshes.new(nome)
    malha.from_pydata(verts, [], faces)
    malha.validate()
    malha.update()
    obj = bpy.data.objects.new(nome, malha)
    obj.data.materials.append(material)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def prisma(p, mats):
    pts = p["contorno"]
    n = len(pts)
    z0, z1 = p["z0"] * MM, p["z1"] * MM
    verts = [(x * MM, y * MM, z0) for x, y in pts] + [(x * MM, y * MM, z1) for x, y in pts]
    faces = [list(range(n - 1, -1, -1)), list(range(n, 2 * n))]
    faces += [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    return _objeto(p["nome"], verts, faces, mats[p["material"]])


def caixa(c, mats):
    sx, sy, sz = (v * MM / 2 for v in c["tamanho"])
    verts = [(x, y, z) for z in (-sz, sz) for y in (-sy, sy) for x in (-sx, sx)]
    faces = [[0, 2, 3, 1], [4, 5, 7, 6], [0, 1, 5, 4], [2, 6, 7, 3], [0, 4, 6, 2], [1, 3, 7, 5]]
    obj = _objeto(c["nome"], verts, faces, mats[c["material"]])
    obj.location = [v * MM for v in c["centro"]]
    obj.rotation_euler = (0, 0, math.radians(c["rotacao"]))
    if c.get("chanfro"):  # quinas arredondadas: o que mais tira o "aspecto de caixa"
        mod = obj.modifiers.new("chanfro", "BEVEL")
        mod.width = min(c["chanfro"] * MM, min(sx, sy, sz) * 0.9)
        mod.segments = 3
        mod.limit_method = "ANGLE"
        for poli in obj.data.polygons:
            poli.use_smooth = True
        obj.modifiers.new("normais", "WEIGHTED_NORMAL")
    return obj


def malha(m, mats):
    verts = [(x * MM, y * MM, z * MM) for x, y, z in m["vertices"]]
    obj = _objeto(m["nome"], verts, m["faces"], mats[m["material"]])
    if m.get("suave"):  # louça, vasos: curva lisa, com as quinas do perfil vivas
        obj.data.shade_smooth()
        obj.data.set_sharp_from_angle(angle=math.radians(40))
    return obj


def camera(d):
    cam = bpy.data.cameras.new(d["nome"])
    obj = bpy.data.objects.new(d["nome"], cam)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = [v * MM for v in d["posicao"]]
    direcao = Vector([v * MM for v in d["alvo"]]) - obj.location
    obj.rotation_euler = direcao.to_track_quat("-Z", "Y").to_euler()
    if d["tipo"] == "ortografica":
        cam.type = "ORTHO"
        cam.ortho_scale = d["escala"] * MM
    else:
        cam.lens = d.get("lente", 18)
        cam.shift_y = d.get("deslocamento", 0.0)  # mais piso no quadro sem inclinar
    cam.clip_start = 0.05
    cam.clip_end = 200
    return obj


def luzes(defs):
    for i, d in enumerate(defs):
        if d["tipo"] == "area":
            luz = bpy.data.lights.new(f"luz-{i}", "AREA")
            luz.shape = "RECTANGLE"
            luz.size, luz.size_y = (v * MM for v in d["tamanho"])
            luz.energy = d["energia"]
            obj = bpy.data.objects.new(luz.name, luz)
            obj.location = [v * MM for v in d["posicao"]]
        elif d["tipo"] == "ceu":  # o céu é o fundo do mundo (abaixo)
            continue
        else:
            luz = bpy.data.lights.new(f"luz-{i}", "SUN")
            luz.energy = d["energia"]
            luz.angle = math.radians(d.get("abertura", 0.53))  # sombra macia na borda
            obj = bpy.data.objects.new(luz.name, luz)
            obj.rotation_euler = Vector(d["direcao"]).to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.collection.objects.link(obj)
    mundo = bpy.data.worlds.new("mundo")
    mundo.use_nodes = True
    fundo = mundo.node_tree.nodes["Background"]
    ceu = next((d for d in defs if d["tipo"] == "ceu"), None)
    fundo.inputs["Color"].default_value = _cor(ceu["cor"]) if ceu else (0.8, 0.85, 0.9, 1)
    fundo.inputs["Strength"].default_value = ceu["energia"] if ceu else 0.2
    if ceu and ceu.get("alto"):  # degradê: claro no horizonte, azul no alto
        nos, links = mundo.node_tree.nodes, mundo.node_tree.links
        direcao = nos.new("ShaderNodeTexCoord").outputs["Generated"]
        xyz = nos.new("ShaderNodeSeparateXYZ")
        links.new(direcao, xyz.inputs["Vector"])
        rampa = nos.new("ShaderNodeValToRGB")
        rampa.color_ramp.elements[0].position = 0.0
        rampa.color_ramp.elements[0].color = _cor(ceu["cor"])
        rampa.color_ramp.elements[1].position = 0.6
        rampa.color_ramp.elements[1].color = _cor(ceu["alto"])
        links.new(xyz.outputs["Z"], rampa.inputs["Fac"])
        links.new(rampa.outputs["Color"], fundo.inputs["Color"])
    bpy.context.scene.world = mundo


def faixa_aviso(cam, saida, aviso, objetos):
    """Faixa vermelha com o aviso no rodapé do quadro, presa à câmera (CLAUDE.md §5.1).

    Fica a 6 cm da lente, no tamanho exato do quadro; só aparece no render desta
    câmera e não vai para o .glb.
    """
    dados = cam.data
    proporcao = saida["altura"] / saida["largura"]
    dist = 0.06  # logo depois do clip_start (0,05): nada da cena fica na frente
    largura = dados.ortho_scale if dados.type == "ORTHO" else dist * dados.sensor_width / dados.lens
    altura = largura * proporcao
    faixa_h = altura * 0.07
    # o deslocamento da lente move o quadro (fração da maior dimensão, aqui a largura)
    y = -altura / 2 + faixa_h / 2 + (0 if dados.type == "ORTHO" else dados.shift_y * largura)

    def emissivo(nome, cor):
        mat = bpy.data.materials.new(nome)
        mat.use_nodes = True
        nos = mat.node_tree.nodes
        nos.clear()
        saida_no = nos.new("ShaderNodeOutputMaterial")
        emissao = nos.new("ShaderNodeEmission")
        emissao.inputs["Color"].default_value = cor
        emissao.inputs["Strength"].default_value = 1.0
        mat.node_tree.links.new(emissao.outputs["Emission"], saida_no.inputs["Surface"])
        return mat

    w2, h2 = largura / 2, faixa_h / 2
    fundo = _objeto(
        f"aviso-fundo-{cam.name}",
        [(-w2, -h2, 0), (w2, -h2, 0), (w2, h2, 0), (-w2, h2, 0)],
        [[0, 1, 2, 3]],
        emissivo("aviso-fundo", (0.527, 0.024, 0.016, 1)),  # --erro #C02B22 (linear)
    )
    fundo.parent = cam
    fundo.location = (0, y, -dist)
    curva = bpy.data.curves.new(f"aviso-texto-{cam.name}", "FONT")
    curva.body = aviso
    curva.align_x = "CENTER"
    curva.align_y = "CENTER"
    curva.size = faixa_h * 0.55
    texto = bpy.data.objects.new(curva.name, curva)
    texto.data.materials.append(emissivo("aviso-texto", (1, 1, 1, 1)))
    bpy.context.scene.collection.objects.link(texto)
    texto.parent = cam
    texto.location = (0, y, -dist + 0.0005)
    objetos.append((fundo, []))
    objetos.append((texto, []))
    return [fundo, texto]


def configurar_render(saida):
    cena = bpy.context.scene
    cena.render.engine = "CYCLES"
    cena.cycles.device = "CPU"
    cena.cycles.samples = saida["amostras"]
    cena.cycles.use_denoising = True
    cena.render.resolution_x = saida["largura"]
    cena.render.resolution_y = saida["altura"]
    cena.render.resolution_percentage = 100
    cena.render.image_settings.file_format = "PNG"
    # AgX: os claros (luminária, sol no piso) não estouram em branco; o "look" devolve o
    # contraste e a saturação que o AgX puro tira, para a cor escolhida continuar legível
    cena.view_settings.view_transform = saida.get("transformacao", "AgX")
    cena.view_settings.look = saida.get("look", "AgX - Medium High Contrast")
    cena.view_settings.exposure = saida.get("exposicao", 0.0)


def main():
    args = sys.argv[sys.argv.index("--") + 1 :]
    cena_json, pasta = Path(args[0]), Path(args[1])
    cena = json.loads(cena_json.read_text(encoding="utf-8"))
    limpar()
    mats = materiais(cena["materiais"])
    objetos = [(prisma(p, mats), p.get("oculto_em", [])) for p in cena["prismas"]]
    objetos += [(caixa(c, mats), c.get("oculto_em", [])) for c in cena["caixas"]]
    objetos += [(malha(m, mats), m.get("oculto_em", [])) for m in cena.get("malhas", [])]
    for obj, oculto_em in objetos:
        if oculto_em:  # vai para o .glb (extras): o visor 3D esconde o teto na vista de cima
            obj["oculto_em"] = ",".join(oculto_em)
    pecas = cena["prismas"] + cena["caixas"] + cena.get("malhas", [])
    for (obj, _), c in zip(objetos, pecas, strict=True):
        for chave, valor in c.get("extras", {}).items():  # móvel e parte: o visor pinta
            obj[chave] = valor
    cameras = [camera(c) for c in cena["cameras"]]
    luzes(cena["luzes"])
    configurar_render(cena["saida"])
    avisos = {}
    if cena.get("aviso"):
        for cam in cameras:
            avisos[cam.name] = faixa_aviso(cam, cena["saida"], cena["aviso"], objetos)

    for i, cam in enumerate(cameras, 1):
        # o orquestrador lê esta linha para a barra de progresso ("imagem 1 de 2")
        print(f"PROGRESSO imagem {i} {len(cameras)} {cam.name}", flush=True)  # noqa: T201
        bpy.context.scene.camera = cam
        for obj, oculto_em in objetos:
            obj.hide_render = cam.name in oculto_em
        for dono, faixa in avisos.items():
            for obj in faixa:
                obj.hide_render = dono != cam.name
        bpy.context.scene.render.filepath = str(pasta / f"render-{cam.name}.png")
        bpy.ops.render.render(write_still=True)

    for faixa in avisos.values():  # o aviso é do PNG, não do modelo 3D
        for obj in faixa:
            bpy.data.objects.remove(obj, do_unlink=True)
    for obj in bpy.context.scene.objects:
        obj.hide_render = False
    cor_lisa(mats)
    bpy.ops.export_scene.gltf(
        filepath=str(pasta / f"{cena.get('modelo') or cena['comodo']}.glb"),
        export_format="GLB",
        export_cameras=False,
        export_lights=False,
        export_apply=True,  # leva o chanfro (modificador) para o .glb
        export_extras=True,  # leva ``oculto_em`` (teto, luminárias) para o visor 3D
    )


if __name__ == "__main__":
    main()
