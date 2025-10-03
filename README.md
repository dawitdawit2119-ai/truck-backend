# backend
Freight App Backend 


## Installation/Dev Steup
### 1. Install [Python 3.11](https://www.python.org/downloads/release/python-3119/)
### 2. Install poetry
```bash
curl -sSL https://install.python-poetry.org | POETRY_VERSION=1.8.4 python3 -
```
### 3. Install packages at project root directory:
```bash
poetry install
```
### 4. Install psql, pg_dump, and set up .pg_service.conf, .pgpass
### 4. Spin up local test db
```bash
docker compose -f docker-compose-testdb.yml up -d
```
### 5. Dump database schema
```bash
pg_dump service=wetruck-dev -s | psql service=local-test (with .pg_service.conf, .pgpass set up)
```
### 5. Start dev envivironment locally (require dotenv/local_dev.env)
    ENV=local_dev poetry run uvicorn src.main:app --reload --host dev.web.wetruck.ai --port 8000

## Test DB and Linting
### Log into the local test db
    PGPASSWORD=test123abc psql -h localhost -U test -d test

### Linting
```bash
poetry run isort src && poetry run black src && poetry run flake8 src && poetry run mypy src
```
## Extra Notes

### Refresh local test db
    1. docker compose -f docker-compose-testdb.yml down -v 
    2. docker compose -f docker-compose-testdb.yml up -d
    3. pg_dump service=wetruck-dev -s | psql service=local-test (with .pg_service.conf, .pgpass set up)

### Pull repo to server
    1. start the ssh agent locally:
        eval $(ssh-agent -s)
        ssh-add ~/.ssh/<your key file>
    2. ssh into the server
        ssh -A -i ~/.ssh/xxx.pem xxx@xxxxxx
    3. go to the directory
        git pull
    4. close the agent after done locally
        eval "$(ssh-agent -k)"

### Build and Deploy dev app in ECS server
    1. Install docker and docker compose
    2. Build
        docker compose build 
        if use locall image do: docker compose build --pull=false
    3. deploy
        docker compose up -d
    4. Test deployment
        curl localhost:8000/healthcheck
    note: docker compose restart to update if still see old version


### Build binary local to deploy in EC2 linux
1. build the binary locally compatible with linux platform

```bash
docker build --platform linux/amd64 -f Dockerfile.build -t app-builder .
docker run --name binary-builder app-builder
docker cp binary-builder:/app/dist/main ../backend_deploy/main
docker stop binary-builder
docker rm binary-builder
cp dotenv/dev.env ../backend_deploy/dotenv/dev.env
```
2. upload files to server
```bash
scp -i ~/.ssh/xxx.pem main xxx@xxxxxx:/xxx/xxx/xxx
scp -i ~/.ssh/xxx.pem dotenv/dev.env xxx@xxxxxx:/xxx/xxx/xxx
```
3. ssh in the server (make sure dotenv/dev.env, docker-compose.yml and main files are in the directory)
```bash
cd ~/wetruck/deploy
```
```bash
docker compose up -d --build --force-recreate
```

### Renew SSL Certificate in EC2
```bash
1. docker stop my-nginx
```
```bash
sudo certbot certonly --standalone \
  -d wetruck.ai -d www.wetruck.ai -d dev-api.wetruck.ai \
  --non-interactive --agree-tos \
  --email todd@wetruck.ai
```
```bash
docker start my-nginx
```

## Terraform Deployments

- Development infrastructure resides in `terraform/` and is applied via the `deploy-dev.yml` workflow.
- Production infrastructure lives in `terraform_prod/` and is applied via the new `deploy-prod.yml` workflow.

## Job Handler Architecture

The stack includes a general purpose Lambda (`job-handler`) that processes jobs
from an SQS queue. Each message body must contain a `job_type` field and an
optional `payload` object. The Lambda dispatches to a specific job
implementation based on `job_type`.

The Lambda uses `AsyncBatchProcessor` from AWS Lambda Powertools to handle SQS
batches concurrently and return partial failure responses when individual
messages fail.

Jobs can be triggered manually by sending a message to the queue or scheduled
using EventBridge Scheduler. A sample schedule named `example-job` is
provisioned which posts an `example` job to the queue every five minutes.
New jobs can be created by adding a class in `src/jobs` and registering it in
`src/jobs/__init__.py`.

## Helpful commands
```bash
docker compose down --rmi all --volumes --remove-orphans
ENV=local_dev docker compose build --no-cache
ENV=local_dev docker compose up -d
```

## Quick serve
```bash
python -m http.server 8000
```

## Command Issue for deployment
When adding ENV VAR, make sure they are added to both lambda functions