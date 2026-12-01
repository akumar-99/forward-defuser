#!/usr/bin/env bash
# Deploy Forward Defuser as a Lambda function with a public function URL.
# Usage: AWS_PROFILE=hackathon AWS_REGION=us-east-1 ./deploy.sh
set -euo pipefail

NAME=forward-defuser
REGION=${AWS_REGION:-us-east-1}
HERE=$(cd "$(dirname "$0")" && pwd)
BUILD=$(mktemp -d)

echo "Building package..."
uv export --frozen --no-dev --no-hashes -q -o "$BUILD/requirements.txt"
uv pip install -q -r "$BUILD/requirements.txt" --target "$BUILD/pkg" \
  --python-platform aarch64-manylinux2014 --python-version 3.12 --only-binary=:all:
cp "$HERE"/defuser.py "$HERE"/lambda_function.py "$HERE"/index.html "$BUILD/pkg/"
(cd "$BUILD/pkg" && zip -qr "$BUILD/fn.zip" .)

ROLE_ARN=$(aws iam get-role --role-name "$NAME-role" --query Role.Arn --output text 2>/dev/null || true)
if [ -z "$ROLE_ARN" ]; then
  echo "Creating IAM role..."
  ROLE_ARN=$(aws iam create-role --role-name "$NAME-role" --query Role.Arn --output text \
    --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}')
  aws iam attach-role-policy --role-name "$NAME-role" \
    --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
  aws iam put-role-policy --role-name "$NAME-role" --policy-name bedrock-invoke \
    --policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Action":["bedrock:InvokeModel","bedrock:InvokeModelWithResponseStream"],"Resource":"*"}]}'
  sleep 10 # IAM propagation
fi

if aws lambda get-function --function-name "$NAME" --region "$REGION" >/dev/null 2>&1; then
  echo "Updating function code..."
  aws lambda update-function-code --function-name "$NAME" --region "$REGION" \
    --zip-file "fileb://$BUILD/fn.zip" >/dev/null
else
  echo "Creating function..."
  aws lambda create-function --function-name "$NAME" --region "$REGION" \
    --runtime python3.12 --architectures arm64 --handler lambda_function.handler \
    --role "$ROLE_ARN" --timeout 120 --memory-size 512 \
    --zip-file "fileb://$BUILD/fn.zip" >/dev/null
  aws lambda wait function-active-v2 --function-name "$NAME" --region "$REGION"
  # A low concurrency limit caps Bedrock spend from the public URL.
  aws lambda put-function-concurrency --function-name "$NAME" --region "$REGION" \
    --reserved-concurrent-executions 3 >/dev/null
  aws lambda create-function-url-config --function-name "$NAME" --region "$REGION" \
    --auth-type NONE >/dev/null
  aws lambda add-permission --function-name "$NAME" --region "$REGION" \
    --statement-id public-url --action lambda:InvokeFunctionUrl \
    --principal '*' --function-url-auth-type NONE >/dev/null
  aws lambda add-permission --function-name "$NAME" --region "$REGION" \
    --statement-id public-invoke --action lambda:InvokeFunction --principal '*' \
    --invoked-via-function-url >/dev/null
fi

aws lambda get-function-url-config --function-name "$NAME" --region "$REGION" \
  --query FunctionUrl --output text
