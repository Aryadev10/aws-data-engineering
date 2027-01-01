import json
import boto3

def lambda_handler(event, context):
    
    glue_client = boto3.client('glue')

    glue_client.start_workflow_run(Name='your-workflow-name')  # Replace with your workflow name

    return {
        'statusCode': 200,
        'body': json.dumps('Pipeline triggered')
    }