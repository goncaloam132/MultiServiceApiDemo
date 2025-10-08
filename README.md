# IS Final - Multi-service ETL + XML Query (Dev Stack)

A Dockerized demo stack with:
- Next.js frontend acting as a BFF
- Django REST API gateway
- gRPC server for CSV → XML/XSD processing and XPath queries
- RabbitMQ + Worker for chunked CSV ingestion
- PostgreSQL as the relational datastore
- GraphQL server (Django + Graphene) for experimentation

## Features
- Chunked and non-chunked CSV upload
- CSV → XML conversion and XSD generation/validation
- Normalized relational model (regions, states, cities, customers, products, orders)
- XPath queries over generated XML via gRPC

## Quick start

Prerequisites: Docker and Docker Compose.

```bash
docker-compose up --build
```

Services:
- Frontend: http://localhost:3000
- REST API (Django): http://localhost:8000
- GraphQL (Graphene): http://localhost:8100/graphql
- RabbitMQ Management: http://localhost:15672 (user/password: user/password)
- Postgres: localhost:5433 (inside network: db:5432)

## Environment variables
Sensitive settings are injected via environment variables (see docker-compose):
- Django: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, DB vars
- REST → gRPC: `GRPC_HOST`, `GRPC_PORT`
- gRPC server: `GRPC_SERVER_PORT`, `MEDIA_PATH`, DB vars, RabbitMQ vars

For local development (without Docker), export the variables or use a local `.env` file (not committed). Example:

```bash
export DJANGO_SECRET_KEY=change-me
export DJANGO_DEBUG=true
export DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
export DBNAME=mydatabase
export DBUSERNAME=myuser
export DBPASSWORD=mypassword
export DBHOST=localhost
export DBPORT=5432
```

## API overview
- POST /api/upload (Next.js) → forwards to REST `/api/upload-file-by-chunks/`
- POST /api/xml/filter-by-city (Next.js) → forwards to REST `/api/query-xml/`
- REST endpoints (Django):
  - POST `/api/upload-file-by-chunks/`
  - POST `/api/upload-file/`
  - POST `/api/query-xml/`

## Security notes
- Secrets are not committed; configure via env vars.
- Debug defaults to `false` unless `DJANGO_DEBUG` is set.
- Do not publish real credentials or data.

## License
This repository is for educational/demo purposes. Add your license of choice.
