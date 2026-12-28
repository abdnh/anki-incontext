from pathlib import Path
from unittest.mock import patch

import pytest

from src import providers
from src.db import Sentence, SentenceDB
from src.exceptions import InContextError, InContextUnsupportedLanguageError
from src.providers.dictionary_com import DictionaryProvider
from src.providers.oxford_learner import OxfordLearnerProvider


def test_fetch_failure_allows_next_provider(tmp_path: Path) -> None:
    with SentenceDB(tmp_path / "sentences.db") as db:
        failing = DictionaryProvider(db, {})
        working = OxfordLearnerProvider(db, {})
        sentence = Sentence("Hello, world!", "world", "eng", working.name)
        failure = ValueError("Invalid response")
        # Providers are popped from the end of the shuffled list.
        with (
            patch.object(providers, "PROVIDERS", [working, failing]),
            patch.object(providers.random, "shuffle"),
            patch.object(failing, "fetch", side_effect=failure),
            patch.object(working, "fetch", return_value=[sentence]),
        ):
            sentences, errors = providers.get_sentences("world", "eng", limit=1)

        assert sentences == [sentence]
        (error,) = errors
        assert error.provider == failing.name
        assert str(error) == str(failure)
        assert isinstance(error.__cause__, InContextError)
        assert error.__cause__.__cause__ is failure


def test_preserves_provider_error(tmp_path: Path) -> None:
    with SentenceDB(tmp_path / "sentences.db") as db:
        provider = DictionaryProvider(db, {})
        error = InContextUnsupportedLanguageError("fra", provider.name)
        with (
            patch.object(provider, "fetch", side_effect=error),
            pytest.raises(InContextUnsupportedLanguageError) as exc,
        ):
            provider.get_sentences("monde", "fra")
        assert exc.value is error
