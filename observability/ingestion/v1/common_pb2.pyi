from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from typing import ClassVar as _ClassVar, Optional as _Optional

DESCRIPTOR: _descriptor.FileDescriptor

class Sender(_message.Message):
    __slots__ = ("application", "environment", "version", "host")
    APPLICATION_FIELD_NUMBER: _ClassVar[int]
    ENVIRONMENT_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    HOST_FIELD_NUMBER: _ClassVar[int]
    application: str
    environment: str
    version: str
    host: str
    def __init__(self, application: _Optional[str] = ..., environment: _Optional[str] = ..., version: _Optional[str] = ..., host: _Optional[str] = ...) -> None: ...
