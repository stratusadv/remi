import hashlib
import secrets

from app.account.constants import (
    ACCOUNT_TOKEN_BYTES,
    ACCOUNT_TOKEN_HASH_LENGTH,
    ACCOUNT_TOKEN_LENGTH_MAX,
    ONE_TIME_CODE_ALPHABET,
    ONE_TIME_CODE_GROUP_LENGTH,
    ONE_TIME_CODE_INPUT_LENGTH_MAX,
    ONE_TIME_CODE_LENGTH,
)


ONE_TIME_CODE_TRANSLATION = str.maketrans({'-': None, 'I': '1', 'L': '1', 'O': '0'})


def one_time_code_format(code: str) -> str:
    if not one_time_code_is_valid(code):
        message = f'only a valid one-time code is formatted, not one of {len(code)} characters'
        raise ValueError(message)

    groups = [
        code[index:index + ONE_TIME_CODE_GROUP_LENGTH]
        for index in range(0, ONE_TIME_CODE_LENGTH, ONE_TIME_CODE_GROUP_LENGTH)
    ]

    return '-'.join(groups)


def one_time_code_generate() -> str:
    code = ''.join(secrets.choice(ONE_TIME_CODE_ALPHABET) for _ in range(ONE_TIME_CODE_LENGTH))

    if not one_time_code_is_valid(code):
        message = f'a generated one-time code has {len(code)} characters outside the alphabet'
        raise RuntimeError(message)

    return code


def one_time_code_is_valid(code: str) -> bool:
    if code != ''.join(code.split()):
        message = 'a one-time code is checked once its whitespace is removed'
        raise ValueError(message)

    if len(code) != ONE_TIME_CODE_LENGTH:
        return False

    return all(character in ONE_TIME_CODE_ALPHABET for character in code)


def one_time_code_normalize(code: str) -> str:
    if len(code) > ONE_TIME_CODE_INPUT_LENGTH_MAX:
        message = f'code must be at most {ONE_TIME_CODE_INPUT_LENGTH_MAX} characters: {len(code)}'
        raise ValueError(message)

    return ''.join(code.split()).upper().translate(ONE_TIME_CODE_TRANSLATION)


def token_generate() -> str:
    token = secrets.token_urlsafe(ACCOUNT_TOKEN_BYTES)

    if not 0 < len(token) <= ACCOUNT_TOKEN_LENGTH_MAX:
        message = f'a generated token has {len(token)} characters'
        raise RuntimeError(message)

    return token


def token_hash(token: str) -> str:
    if not 0 < len(token) <= ACCOUNT_TOKEN_LENGTH_MAX:
        message = f'token must be 1 to {ACCOUNT_TOKEN_LENGTH_MAX} characters: {len(token)}'
        raise ValueError(message)

    digest = hashlib.sha256(token.encode()).hexdigest()

    if len(digest) != ACCOUNT_TOKEN_HASH_LENGTH:
        message = f'a token hash has {len(digest)} characters'
        raise RuntimeError(message)

    return digest
