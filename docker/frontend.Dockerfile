# Tela compilada + nginx que entrega a tela e repassa /api para a API (mesmo endereço).
FROM node:24.24.0-alpine AS tela
WORKDIR /tela
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
ENV VITE_API_URL=/api
RUN npm run build

FROM nginx:1.30.9-alpine
COPY docker/nginx.conf /etc/nginx/nginx.conf
USER nginx
COPY --from=tela /tela/dist /usr/share/nginx/html
