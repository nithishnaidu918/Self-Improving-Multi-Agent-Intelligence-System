FROM node:22-alpine
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY package*.json ./
RUN npm install --no-audit --no-fund
COPY . .
ENV EVO_API_ORIGIN=http://api:8000
RUN npm run build
CMD ["npm", "start", "--", "-H", "0.0.0.0"]
