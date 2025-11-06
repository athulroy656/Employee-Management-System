from django.utils.deprecation import MiddlewareMixin
from django.contrib import messages

class NoCacheMiddleware(MiddlewareMixin):
    """
    Middleware to add cache control headers to all authenticated responses
    to prevent access to authenticated pages after logout using the back button
    """
    def process_response(self, request, response):
        # Only add no-cache headers if user is authenticated
        if request.user.is_authenticated:
            # Set headers to prevent caching for authenticated users
            response['Cache-Control'] = 'no-cache, no-store, must-revalidate, max-age=0'
            response['Pragma'] = 'no-cache'
            response['Expires'] = '0'
        return response

class MessageClearingMiddleware(MiddlewareMixin):
    """
    Middleware to ensure Django messages are cleared after being displayed once.
    This prevents messages from persisting across multiple page views.
    """
    def process_response(self, request, response):
        # Check if the response is rendering a template (HTML response)
        if response.get('content-type', '').startswith('text/html'):
            # Get the messages storage
            storage = messages.get_messages(request)
            # Mark all messages as used so they don't appear again
            for message in storage:
                pass  # Just iterating through messages marks them as used
            # Make sure the storage knows the messages have been used
            storage.used = True
        return response
