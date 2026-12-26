SQS queue

aws sqs create-queue `
  --queue-name devops-orders `
  --endpoint-url $env:AWS_ENDPOINT_URL

aws sqs list-queues `
  --endpoint-url $env:AWS_ENDPOINT_URL
  
$queueUrl = "http://localhost:4566/000000000000/devops-orders"

aws sqs send-message `
  --queue-url $queueUrl `
  --message-body '{"orderId":"1001","status":"CREATED"}' `
  --endpoint-url $env:AWS_ENDPOINT_URL


-------------------------------------

$dlq = aws sqs create-queue `
  --queue-name orders-dlq `
  --endpoint-url $env:AWS_ENDPOINT_URL | ConvertFrom-Json

$dlqUrl = $dlq.QueueUrl

$dlqArn = aws sqs get-queue-attributes `
  --queue-url $dlqUrl `
  --attribute-names QueueArn `
  --query "Attributes.QueueArn" `
  --output text `
  --endpoint-url $env:AWS_ENDPOINT_URL

$redrive = @{
  deadLetterTargetArn = $dlqArn
  maxReceiveCount = "3"
} | ConvertTo-Json -Compress

$attributes = @{
  VisibilityTimeout = "45"
  RedrivePolicy = $redrive
} | ConvertTo-Json -Compress

$main = aws sqs create-queue --queue-name orders-queue --endpoint-url $env:AWS_ENDPOINT_URL | ConvertFrom-Json

$queueUrl = $main.QueueUrl

$queueArn = aws sqs get-queue-attributes `
  --queue-url $queueUrl `
  --attribute-names QueueArn `
  --query "Attributes.QueueArn" `
  --output text `
  --endpoint-url $env:AWS_ENDPOINT_URL

Write-Host "Main queue: $queueUrl"
Write-Host "Main queue ARN: $queueArn"
Write-Host "DLQ ARN: $dlqArn"

Connect SQS to the consumer Lambda

First retrieve the Lambda ARN:

$consumerArn = aws lambda get-function `
  --function-name order-consumer `
  --query "Configuration.FunctionArn" `
  --output text `
  --endpoint-url $env:AWS_ENDPOINT_URL
  
Write-Host $consumerArn

Create the SQS event source mapping:

aws lambda create-event-source-mapping `
  --function-name order-consumer `
  --event-source-arn $queueArn `
  --batch-size 1 `
  --endpoint-url $env:AWS_ENDPOINT_URL

Verify

aws lambda list-event-source-mappings `
  --function-name order-consumer `
  --endpoint-url $env:AWS_ENDPOINT_URL
  
  This connects the queue to Lambda. The event-source poller receives messages and invokes the consumer.
  
6. Create the API Gateway endpoint
We will expose POST /orders through API Gateway and integrate it with order-producer.

Get the producer ARN

$producerArn = aws lambda get-function `
  --function-name order-producer `
  --query "Configuration.FunctionArn" `
  --output text `
  --endpoint-url $env:AWS_ENDPOINT_URL
  
  Create a REST API and resource:
  
$api = aws apigateway create-rest-api `
  --name "DevOps-Order-API" `
  --endpoint-url $env:AWS_ENDPOINT_URL | ConvertFrom-Json

$apiId = $api.id

$rootId = aws apigateway get-resources `
  --rest-api-id $apiId `
  --query 'items[?path==`/`].id' `
  --output text `
  --endpoint-url $env:AWS_ENDPOINT_URL

$resource = aws apigateway create-resource `
  --rest-api-id $apiId `
  --parent-id $rootId `
  --path-part orders `
  --endpoint-url $env:AWS_ENDPOINT_URL | ConvertFrom-Json

$resourceId = $resource.id

---------------------------
Add the POST method:

aws apigateway put-method `
  --rest-api-id $apiId `
  --resource-id $resourceId `
  --http-method POST `
  --authorization-type NONE `
  --endpoint-url $env:AWS_ENDPOINT_URL
  
Connect API Gateway to Lambda:
$integrationUri = "arn:aws:apigateway:us-east-1:lambda:path/2015-03-31/functions/$producerArn/invocations"

aws apigateway put-integration `
  --rest-api-id $apiId `
  --resource-id $resourceId `
  --http-method POST `
  --type AWS_PROXY `
  --integration-http-method POST `
  --uri $integrationUri `
  --endpoint-url $env:AWS_ENDPOINT_URL
  
  Allow API Gateway to invoke the producer:
  
  aws lambda add-permission `
  --function-name order-producer `
  --statement-id apigateway-orders-post `
  --action lambda:InvokeFunction `
  --principal apigateway.amazonaws.com `
  --source-arn "arn:aws:execute-api:us-east-1:000000000000:$apiId/*/POST/orders" `
  --endpoint-url $env:AWS_ENDPOINT_URL
  
 Deploy the API:
 
 aws apigateway create-deployment `
  --rest-api-id $apiId `
  --stage-name dev `
  --endpoint-url $env:AWS_ENDPOINT_URL
  
  Your API URL:
  
  $apiUrl = "http://localhost:4566/restapis/$apiId/dev/_user_request_/orders"

Write-Host $apiUrl


Your API URL:
$apiUrl = "http://localhost:4566/restapis/$apiId/dev/_user_request_/orders"

Write-Host $apiUrl


The API Gateway integration and deployment commands follow Floci's documented REST API workflow. 
GitHub

7. Test the successful workflow
Submit a test order:
$body = @{
  orderId = "ORD-1001"
  customerId = "CUST-101"
  amount = 2500
} | ConvertTo-Json

Invoke-RestMethod `
  -Method POST `
  -Uri $apiUrl `
  -ContentType "application/json" `
  -Body $body


Expected API response:
{
  "message": "Order accepted",
  "orderId": "ORD-1001",
  "status": "RECEIVED"
}


Expected result
 The order should enter SQS, the consumer should process it, and DynamoDB should contain the completed order.

$failEnv = @{
  Variables = @{
    TABLE_NAME = "Orders"
    AWS_REGION = "us-east-1"
    FORCE_FAIL = "true"
  }
} | ConvertTo-Json -Compress

aws lambda update-function-configuration `
  --function-name order-consumer `
  --environment $failEnv `
  --endpoint-url $env:AWS_ENDPOINT_URL
