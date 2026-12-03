#!/usr/bin/env bash
# Deploy the S3-triggered log-processor Lambda to REAL AWS.
# Prerequisites: AWS CLI configured, the DynamoDB table + S3 bucket already exist.
#
# Required env vars:
#   LAMBDA_ROLE_ARN   IAM role for the Lambda (see iam/lambda-policy.json + trust policy in README)
#   S3_BUCKET         bucket that stores the job logs
# Optional: AWS_REGION (default ap-south-1), DYNAMODB_TABLE (default cloudsim-jobs)
set -euo pipefail
cd "$(dirname "$0")/.."

: "${LAMBDA_ROLE_ARN:?Set LAMBDA_ROLE_ARN}"
: "${S3_BUCKET:?Set S3_BUCKET}"
REGION="${AWS_REGION:-ap-south-1}"
TABLE="${DYNAMODB_TABLE:-cloudsim-jobs}"
FN="cloudsim-log-processor"

ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
(cd lambda_fn && zip -q -j /tmp/${FN}.zip log_processor.py)

if aws lambda get-function --function-name "$FN" --region "$REGION" >/dev/null 2>&1; then
  echo "==> Updating existing function"
  aws lambda update-function-code --function-name "$FN" --zip-file "fileb:///tmp/${FN}.zip" --region "$REGION" >/dev/null
else
  echo "==> Creating function"
  aws lambda create-function --function-name "$FN" --runtime python3.12 \
    --handler log_processor.handler --role "$LAMBDA_ROLE_ARN" \
    --zip-file "fileb:///tmp/${FN}.zip" --timeout 30 \
    --environment "Variables={TABLE_NAME=${TABLE}}" --region "$REGION" >/dev/null
  aws lambda wait function-active --function-name "$FN" --region "$REGION"
fi

echo "==> Allowing S3 to invoke the function"
aws lambda add-permission --function-name "$FN" --statement-id s3-invoke \
  --action lambda:InvokeFunction --principal s3.amazonaws.com \
  --source-arn "arn:aws:s3:::${S3_BUCKET}" --source-account "$ACCOUNT_ID" \
  --region "$REGION" >/dev/null 2>&1 || echo "   (permission already exists)"

echo "==> Configuring S3 notification (logs/*.json -> Lambda)"
FN_ARN=$(aws lambda get-function --function-name "$FN" --region "$REGION" --query Configuration.FunctionArn --output text)
aws s3api put-bucket-notification-configuration --bucket "$S3_BUCKET" --notification-configuration "{
  \"LambdaFunctionConfigurations\": [{
    \"LambdaFunctionArn\": \"${FN_ARN}\",
    \"Events\": [\"s3:ObjectCreated:*\"],
    \"Filter\": {\"Key\": {\"FilterRules\": [{\"Name\": \"prefix\", \"Value\": \"logs/\"}, {\"Name\": \"suffix\", \"Value\": \".json\"}]}}
  }]
}"
echo "Done. Submit a job; its item in DynamoDB will gain a 'log_summary' field."
