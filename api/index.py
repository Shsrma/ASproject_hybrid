"""
Vercel serverless function entry point for BlockShareCloud Flask app.
Maps HTTP requests to Flask application.
"""

from python.blocksharecloud.app import create_app

app = create_app()


def handler(request):
    """
    Vercel serverless function handler.
    Maps Vercel request/response to Flask WSGI application.
    
    Args:
        request: Vercel request object
        
    Returns:
        Response object with status, body, and headers
    """
    with app.test_client() as client:
        # Forward request to Flask app
        response = client.open(
            request.path,
            method=request.method,
            data=request.body,
            headers=dict(request.headers) if request.headers else {}
        )
        
        return {
            'statusCode': response.status_code,
            'body': response.get_data(as_text=True),
            'headers': dict(response.headers)
        }
