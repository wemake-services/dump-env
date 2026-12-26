from pathlib import Path

import pytest
from syrupy.assertion import SnapshotAssertion

from dump_env import dumper


def simple_environ(
    prefix: str = '',
    env_value: str = 'value',
) -> dict[str, str]:
    """Returns dict with example environment with given prefix and value."""
    return {f'{prefix}key': env_value, 'a': 'b'}


def same_environ() -> dict[str, str]:
    """Returns dict with example environment with given prefix and value."""
    return {'NORMAL_KEY': 'test'}


def multiple_variables_with_prefix() -> dict[str, str]:
    """Returns dict with environment with multiple prefixed variables."""
    return {
        'SECRET_DJANGO_SECRET_KEY': 'test',
        'SECRET_SECRET_VALUE': 'value',
    }


@pytest.mark.usefixtures('env_file')
class TestParse:
    """Test parse function."""

    def test_parse_normal(self, env_file: str) -> None:
        """Ensures that given env keys are present in output."""
        parsed_data = dumper._parse(env_file)  # ruff: ignore[private-member-access]

        assert isinstance(parsed_data, dict)
        assert 'NORMAL_KEY' in parsed_data
        assert parsed_data['NORMAL_KEY'] == 'SOMEVALUE'

    def test_parse_exceptions(self, env_file: str) -> None:
        """Ensures that unknown env keys are not present in output."""
        parsed_data = dumper._parse(env_file)  # ruff: ignore[private-member-access]

        assert isinstance(parsed_data, dict)
        assert 'COMMENTED_KEY' not in parsed_data
        assert 'KEY_WITH_NO_ASSIGNMENT' not in parsed_data

    def test_parse_utf8_bom(self, tmp_path: Path) -> None:
        """Ensures that a leading UTF-8 BOM is not part of the first key."""
        template = tmp_path / '.env.template'
        template.write_bytes(b'\xef\xbb\xbfFIRST=1\r\nSECOND=2\r\n')

        parsed_data = dumper._parse(str(template))  # ruff: ignore[private-member-access]

        assert parsed_data == {'FIRST': '1', 'SECOND': '2'}


@pytest.mark.usefixtures('monkeypatch', 'env_file')
class TestDump:
    """Test dump function."""

    def test_with_default_arguments(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Dumper without options return unmodified environment variables."""
        monkeypatch.setattr(dumper, 'environ', simple_environ())
        dump_result = dumper.dump()

        assert list(dump_result.keys()) == ['a', 'key']
        assert dump_result['key'] == 'value'
        assert dump_result['a'] == 'b'

    def test_with_prefix(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Dumper with prefix option should return requested variables."""
        prefix = 'P_'
        monkeypatch.setattr(
            dumper,
            'environ',
            simple_environ(prefix=prefix),
        )
        dump_result = dumper.dump(prefixes=[prefix])

        assert len(dump_result.keys()) == 1
        assert dump_result['key'] == 'value'

    def test_with_template(
        self,
        monkeypatch: pytest.MonkeyPatch,
        env_file: str,
    ) -> None:
        """Dumper with template option return variables for given template."""
        monkeypatch.setattr(dumper, 'environ', simple_environ())
        dump_result = dumper.dump(template=env_file)

        assert list(dump_result.keys()) == ['NORMAL_KEY', 'a', 'key']
        assert dump_result['key'] == 'value'
        assert dump_result['a'] == 'b'
        assert dump_result['NORMAL_KEY'] == 'SOMEVALUE'

    def test_with_two_options(
        self,
        monkeypatch: pytest.MonkeyPatch,
        env_file: str,
    ) -> None:
        """Check both prefix and template options works together."""
        prefix = 'P_'
        monkeypatch.setattr(
            dumper,
            'environ',
            simple_environ(prefix=prefix),
        )
        dump_result = dumper.dump(template=env_file, prefixes=[prefix])

        assert list(dump_result.keys()) == ['NORMAL_KEY', 'key']
        assert dump_result['key'] == 'value'
        assert dump_result['NORMAL_KEY'] == 'SOMEVALUE'

    def test_with_multiple_prefixes(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """With multiple prefixes further prefixed variable replace previous."""
        first_prefix = 'P1_'
        monkeypatch.setattr(
            dumper,
            'environ',
            simple_environ(prefix=first_prefix),
        )
        second_prefix = 'P2_'
        monkeypatch.setattr(
            dumper,
            'environ',
            simple_environ(
                prefix=second_prefix,
                env_value='another_value',
            ),
        )
        dump_result = dumper.dump(prefixes=[first_prefix, second_prefix])

        assert len(dump_result.keys()) == 1
        assert dump_result['key'] == 'another_value'


@pytest.mark.usefixtures('monkeypatch', 'env_file')
class TestDumpRegression:
    """Test dump function (regression)."""

    def test_same_environ(
        self,
        monkeypatch: pytest.MonkeyPatch,
        env_file: str,
    ) -> None:
        """Dumper should return unmodified environment variables by default."""
        monkeypatch.setattr(
            dumper,
            'environ',
            same_environ(),
        )
        dump_result = dumper.dump(template=env_file)

        # Should contain the value from env, not from template:
        assert dump_result['NORMAL_KEY'] == 'test'

    def test_multiple_vars_with_prefix(
        self,
        monkeypatch: pytest.MonkeyPatch,
        env_file: str,
        snapshot: SnapshotAssertion,
    ) -> None:
        """Dumper with prefix option should return all prefixed variables."""
        monkeypatch.setattr(
            dumper,
            'environ',
            multiple_variables_with_prefix(),
        )
        dump_result = dumper.dump(template=env_file, prefixes=['SECRET_'])
        # Only prefix should be changed, other parts should not:
        assert dump_result == snapshot
