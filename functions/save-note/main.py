import json
import boto3

from lotion_auth import Unauthorized, verified_email

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table("lotion-30145429")


def response(status, body):
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json"
        },
        "body": json.dumps(body)
    }


def lambda_handler(event, context):
    try:
        email = verified_email(event)
    except Unauthorized as e:
        print(e)
        return response(401, {"error": "Unauthorized"})
    except Exception as e:
        # e.g. GOOGLE_CLIENT_ID missing or Google's certs unreachable
        print(e)
        return response(500, {"error": "Internal server error"})

    try:
        id = (event.get("queryStringParameters") or {})["id"]
        data = json.loads(event["body"])
        item = {
            "email": email,
            "id": id,
            "title": data["title"],
            "body": data["body"],
            "last_modified": data["lastModified"]
        }
        table.put_item(Item=item)
        return response(200, {"message": "Item updated successfully"})
    except (KeyError, TypeError, ValueError) as e:
        print(e)
        return response(400, {"error": "Bad request"})
    except Exception as e:
        print(e)
        return response(500, {"error": "Internal server error"})
