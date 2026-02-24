import json
import boto3
import os
from datetime import datetime

# Initialize the DynamoDB client
# The table name is passed as an environment variable for best practice
TABLE_NAME = os.environ.get('DYNAMODB_TABLE', 'PrawahTrafficData')
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table(TABLE_NAME)

def lambda_handler(event, context):
    """
    AWS Lambda handler to process incoming traffic data from the simulation.
    It expects a JSON payload via a POST request.
    """
    print(f"Received event: {event}")

    try:
        # The actual data is in the 'body' of the API Gateway event
        if 'body' in event:
            body = json.loads(event['body'])
        else:
            # For direct testing
            body = event
            
        # Add a partition key and sort key for DynamoDB
        body['PartitionKey'] = 'METRICS'
        body['Timestamp'] = int(body.get('timestamp', int(datetime.now().timestamp())))
        
        # Put the item into the DynamoDB table
        table.put_item(Item=body)
        
        print(f"Successfully inserted data into DynamoDB: {body}")
        
        # Return a success response
        return {
            'statusCode': 200,
            'headers': {
                'Access-Control-Allow-Origin': '*', # Enable CORS for the dashboard
                'Content-Type': 'application/json'
            },
            'body': json.dumps({'message': 'Data received successfully!'})
        }

    except json.JSONDecodeError:
        return {'statusCode': 400, 'body': json.dumps('Invalid JSON format in request body')}
    except Exception as e:
        print(f"Error processing request: {e}")
        return {
            'statusCode': 500,
            'body': json.dumps(f'Internal Server Error: {str(e)}')
        }