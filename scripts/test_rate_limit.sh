#!/bin/bash

# Simulate 10 login requests in quick succession
for i in {1..500}; do
  echo "---- Response $i ----"
  curl -X 'POST' \
  'https://dev-api.wetruck.ai/api/v1/auth/login' \
  -H 'accept: application/json' \
  -H 'Content-Type: application/json' \
  -d '{
    "email": "a61210@hotmail.com",
    "password": "Asdf12345!",
    "userType": "shipper"
    }'
  echo
done
