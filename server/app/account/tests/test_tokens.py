from __future__ import annotations

import hashlib
import re
import secrets

import pytest

from types import SimpleNamespace

from app.account import tokens
from app.account.constants import ACCOUNT_TOKEN_HASH_LENGTH, ACCOUNT_TOKEN_LENGTH_MAX
from app.account.tokens import (
    one_time_code_format,
    one_time_code_generate,
    one_time_code_is_valid,
    one_time_code_normalize,
    token_generate,
    token_hash,
)


CROCKFORD_CHARACTERS = frozenset('0123456789ABCDEFGHJKMNPQRSTVWXYZ')
ONE_TIME_CODE_PATTERN = re.compile(r'[0-9A-HJKMNP-TV-Z]{4}(?:-[0-9A-HJKMNP-TV-Z]{4}){2}')
ONE_TIME_CODE_SAMPLES = 500
TOKEN_PATTERN = re.compile(r'[A-Za-z0-9_-]{43}')
TOKEN_SAMPLES = 200


class DigestShort:
    def hexdigest(self) -> str:
        return 'abc123'


def _digest_short(data: bytes) -> DigestShort:
    assert isinstance(data, bytes)
    assert data

    return DigestShort()


def test_tokens_are_url_safe_distinct_and_stored_as_their_sha256_digest() -> None:
    generated = [token_generate() for _ in range(TOKEN_SAMPLES)]

    for token in generated:
        digest = hashlib.sha256(token.encode()).hexdigest()

        assert TOKEN_PATTERN.fullmatch(token) is not None, token
        assert token_hash(token) == digest
        assert len(token_hash(token)) == ACCOUNT_TOKEN_HASH_LENGTH

    assert len(set(generated)) == TOKEN_SAMPLES


def test_token_hash_accepts_one_to_the_maximum_characters_and_refuses_the_rest() -> None:
    longest = 'k' * ACCOUNT_TOKEN_LENGTH_MAX
    overlong = 'k' * (ACCOUNT_TOKEN_LENGTH_MAX + 1)

    assert len(token_hash('k')) == ACCOUNT_TOKEN_HASH_LENGTH
    assert len(token_hash(longest)) == ACCOUNT_TOKEN_HASH_LENGTH
    assert token_hash(longest) == hashlib.sha256(longest.encode()).hexdigest()

    for refused in ('', overlong):
        with pytest.raises(ValueError, match=f'token must be 1 to {ACCOUNT_TOKEN_LENGTH_MAX}'):
            token_hash(refused)


def test_token_generator_that_returns_an_empty_token_is_a_programming_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    longest = 'k' * ACCOUNT_TOKEN_LENGTH_MAX

    monkeypatch.setattr(secrets, 'token_urlsafe', lambda _: 'k')

    assert token_generate() == 'k'

    monkeypatch.setattr(secrets, 'token_urlsafe', lambda _: longest)

    assert token_generate() == longest

    monkeypatch.setattr(secrets, 'token_urlsafe', lambda _: '')

    with pytest.raises(RuntimeError, match='a generated token has 0 characters'):
        token_generate()


def test_token_digest_of_the_wrong_length_is_a_programming_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hashlib_short = SimpleNamespace(sha256=_digest_short)

    assert token_hash('avery') == hashlib.sha256(b'avery').hexdigest()

    monkeypatch.setattr(tokens, 'hashlib', hashlib_short)

    with pytest.raises(RuntimeError, match='a token hash has 6 characters'):
        token_hash('avery')


def test_one_time_codes_are_distinct_three_group_crockford_codes_using_every_character() -> None:
    generated = [one_time_code_generate() for _ in range(ONE_TIME_CODE_SAMPLES)]
    characters = {character for code in generated for character in code}

    for code in generated:
        formatted = one_time_code_format(code)

        assert ONE_TIME_CODE_PATTERN.fullmatch(formatted) is not None, formatted
        assert formatted.replace('-', '') == code
        assert one_time_code_is_valid(code)

    assert len(set(generated)) == ONE_TIME_CODE_SAMPLES
    assert characters == CROCKFORD_CHARACTERS


def test_one_time_code_comes_back_from_each_way_a_person_retypes_it() -> None:
    for _ in range(ONE_TIME_CODE_SAMPLES):
        code = one_time_code_generate()
        formatted = one_time_code_format(code)

        retyped = (
            formatted,
            formatted.lower(),
            code,
            formatted.replace('-', ' '),
            f'  {formatted}\n',
            formatted.replace('1', 'I').replace('0', 'O'),
            formatted.replace('1', 'l').replace('0', 'o').lower(),
            ' - '.join(formatted.split('-')),
        )

        for typed in retyped:
            assert one_time_code_normalize(typed) == code, typed


def test_one_time_code_validity_refuses_a_wrong_length_or_a_character_off_the_alphabet() -> None:
    code = one_time_code_generate()

    refused = (
        '',
        code[:-1],
        code + code[0],
        code[:-1] + 'U',
        code[:-1] + 'I',
        code[:-1] + 'L',
        code[:-1] + 'O',
        code.lower() if code.lower() != code else code[:-1] + 'a',
        one_time_code_format(code),
    )

    assert one_time_code_is_valid(code)

    for candidate in refused:
        assert not one_time_code_is_valid(candidate), candidate

        with pytest.raises(ValueError, match='only a valid one-time code is formatted'):
            one_time_code_format(candidate)

    with pytest.raises(ValueError, match='checked once its whitespace is removed'):
        one_time_code_is_valid(f' {code}\n')


def test_one_time_code_normalize_takes_sixty_four_characters_and_refuses_more() -> None:
    longest = ' ' * 52 + 'ABCD-EFGH-JK'

    assert len(longest) == 64
    assert one_time_code_normalize(longest) == 'ABCDEFGHJK'

    with pytest.raises(ValueError, match='code must be at most 64 characters: 65'):
        one_time_code_normalize(' ' + longest)


def test_one_time_code_generator_drawing_outside_the_alphabet_is_a_programming_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(secrets, 'choice', lambda _: 'U')

    with pytest.raises(RuntimeError, match='a generated one-time code has 12 characters outside'):
        one_time_code_generate()
