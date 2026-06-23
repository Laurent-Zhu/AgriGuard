from rest_framework.response import Response


def api_response(data=None, code='OK', message='success', status=200):
    return Response(
        {'code': code, 'message': message, 'data': data},
        status=status,
    )


def api_error(code, message, status, data=None):
    return api_response(data=data, code=code, message=message, status=status)
