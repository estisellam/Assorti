"""Bounded, content-free validation diagnostics.

Schema names and standard error codes are trusted; messages, dynamic dictionary
keys, validator context, rejected values and exception strings are not.
"""
from collections.abc import Iterable, Mapping
from functools import lru_cache
from typing import get_args

from pydantic import BaseModel, ValidationError
from pydantic_core import ErrorType

MAX_ERRORS = 20
MAX_PATH_PARTS = 8
_STANDARD_ERROR_TYPES = frozenset(get_args(ErrorType))
_ROOTS = frozenset({'body', 'path', 'query', 'header', 'cookie'})


@lru_cache(maxsize=64)
def schema_fields(model: type[BaseModel]) -> frozenset[str]:
    """Read only developer-defined property names, never payload keys."""
    names: set[str] = set()
    def visit(value):
        if isinstance(value, dict):
            properties = value.get('properties')
            if isinstance(properties, dict):
                names.update(properties)
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)
    visit(model.model_json_schema())
    return frozenset(names)


def safe_validation_errors(errors: Iterable[Mapping], fields: frozenset[str]) -> list[dict]:
    result = []
    for error in errors:
        if len(result) >= MAX_ERRORS:
            break
        path = []
        for index, part in enumerate(error.get('loc', ())):
            if index >= MAX_PATH_PARTS:
                break
            if type(part) is int:
                # Pydantic also puts numeric dictionary keys in loc. Do not
                # mistake a submitted identifier/PIN for a harmless list index.
                path.append('<index>')
            elif isinstance(part, str) and (part in fields or (index == 0 and part in _ROOTS)):
                path.append(part)
            else:
                path.append('<field>')
        error_type = error.get('type')
        result.append({'type': error_type if isinstance(error_type, str) and error_type in _STANDARD_ERROR_TYPES else 'validation_error',
                       'loc': path})
    return result


def model_validation_diagnostics(error: ValidationError, model: type[BaseModel]) -> dict:
    return {'category': 'schema_validation', 'error_count': error.error_count(),
            'validation_errors': safe_validation_errors(
                error.errors(include_input=False, include_context=False, include_url=False),
                schema_fields(model),
            )}


def request_schema_fields(request) -> frozenset[str]:
    """Use the declared route schema, not the request body or submitted keys."""
    dependant = getattr(request.scope.get('route'), 'dependant', None) if request is not None else None
    names: set[str] = set()
    if dependant is not None:
        for group in ('body_params', 'path_params', 'query_params', 'header_params', 'cookie_params'):
            for field in getattr(dependant, group, ()):
                names.add(field.name)
                if isinstance(field.alias, str):
                    names.add(field.alias)
                annotation = getattr(field.field_info, 'annotation', None)
                if isinstance(annotation, type) and issubclass(annotation, BaseModel):
                    names.update(schema_fields(annotation))
    return frozenset(names)
