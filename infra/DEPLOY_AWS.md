# Deploy DelayBack to AWS App Runner

App Runner runs the Docker image and gives a public HTTPS URL. Region: `eu-west-2` (London).
Secrets go in App Runner environment variables, never in the image.

## 0. Once: tools and sign-in (needs you)
```bash
aws --version            # AWS CLI v2
docker --version
aws configure            # or: aws sso login --profile <your-profile>
export AWS_REGION=eu-west-2
export ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
```

## 1. Build and push the image to ECR
On an Apple Silicon Mac, build for amd64 (App Runner runs x86_64).
```bash
aws ecr create-repository --repository-name delayback --region $AWS_REGION || true
aws ecr get-login-password --region $AWS_REGION | docker login --username AWS --password-stdin $ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com
docker build --platform linux/amd64 -t delayback .
docker tag delayback:latest $ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/delayback:latest
docker push $ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/delayback:latest
```

## 2. Role that lets App Runner pull from ECR (once)
```bash
cat > /tmp/trust.json <<'EOF'
{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"build.apprunner.amazonaws.com"},"Action":"sts:AssumeRole"}]}
EOF
aws iam create-role --role-name AppRunnerECRAccess --assume-role-policy-document file:///tmp/trust.json || true
aws iam attach-role-policy --role-name AppRunnerECRAccess \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSAppRunnerServicePolicyForECRAccess
```

## 3. Create the service
Put your real keys in the shell first (`export HAI_API_KEY=...` etc.); they are sent as env vars.
```bash
cat > /tmp/apprunner.json <<EOF
{
  "ServiceName": "delayback",
  "SourceConfiguration": {
    "AuthenticationConfiguration": {"AccessRoleArn": "arn:aws:iam::$ACCOUNT_ID:role/AppRunnerECRAccess"},
    "AutoDeploymentsEnabled": false,
    "ImageRepository": {
      "ImageIdentifier": "$ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/delayback:latest",
      "ImageRepositoryType": "ECR",
      "ImageConfiguration": {
        "Port": "8000",
        "RuntimeEnvironmentVariables": {
          "DEMO_MODE": "true",
          "HAI_API_KEY": "$HAI_API_KEY",
          "USE_CUSTOM_TOOLS": "true",
          "USE_ELEVENLABS": "${USE_ELEVENLABS:-false}",
          "ELEVENLABS_API_KEY": "${ELEVENLABS_API_KEY:-}",
          "ELEVENLABS_AGENT_ID": "${ELEVENLABS_AGENT_ID:-}"
        }
      }
    }
  },
  "InstanceConfiguration": {"Cpu": "1 vCPU", "Memory": "2 GB"},
  "HealthCheckConfiguration": {"Protocol": "HTTP", "Path": "/api/state"}
}
EOF
aws apprunner create-service --cli-input-json file:///tmp/apprunner.json --region $AWS_REGION
```

## 4. Get the URL (takes ~3–5 min)
```bash
aws apprunner list-services --region $AWS_REGION \
  --query "ServiceSummaryList[?ServiceName=='delayback'].[Status,ServiceUrl]" --output table
```
Open `https://<ServiceUrl>`. Add that domain to the ElevenLabs agent allowlist if you set one.

## Redeploy after a change
```bash
docker build --platform linux/amd64 -t delayback . && docker tag delayback:latest $ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/delayback:latest \
 && docker push $ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/delayback:latest
SERVICE_ARN=$(aws apprunner list-services --region $AWS_REGION --query "ServiceSummaryList[?ServiceName=='delayback'].ServiceArn" --output text)
aws apprunner start-deployment --service-arn $SERVICE_ARN --region $AWS_REGION
```

Note: claim history is kept in a local JSON file inside the container, so it resets on redeploy. That is fine for the demo.
