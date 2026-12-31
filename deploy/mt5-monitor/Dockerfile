FROM node:24-alpine
WORKDIR /app
COPY server.mjs ./
COPY public/index.html public/app.js public/style.css ./public/
USER node
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD ["node", "-e", "fetch('http://127.0.0.1:8080/healthz').then(r=>process.exit(r.status===204?0:1),()=>process.exit(1))"]
CMD ["node", "server.mjs"]
