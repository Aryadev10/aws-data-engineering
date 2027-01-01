import boto3
import os
from dotenv import load_dotenv

load_dotenv("your-env-file-path")  # Replace with the path to your .env file

aws_access_key_id = os.getenv("aws_access_key_id")
aws_secret_access_key = os.getenv("aws_secret_access_key")

s3_client = boto3.client(
    "s3",
    region_name="your-region",  # Replace with your desired region
    aws_access_key_id=aws_access_key_id,
    aws_secret_access_key=aws_secret_access_key
)
# list all s3 buckets
buckets=s3_client.list_buckets()
for bucket in buckets['Buckets']:
    print(f'Bucket Name: {bucket["Name"]}, Creation Date: {bucket["CreationDate"]}')