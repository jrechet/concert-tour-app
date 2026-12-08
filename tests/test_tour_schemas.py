"""Unit tests for the tour rename schema (`TourRename`), the tour list
query schema (`TourListQuery`), and the matching `Tour` model-level name
validation.
"""

import importlib.util
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.models.tour import TOUR_NAME_MAX_LENGTH, Tour, TourStatus
from src.schemas.tour import TourListQuery, TourRename

_MIGRATION_PATH = (
    Path(__file__).resolve().parent.parent
    / "migrations"
    / "versions"
    / "8599d4af0f66_align_tour_status_enum.py"
)


def _load_migration_module():
    """Load `8599d4af0f66_align_tour_status_enum.py` by file path: its
    filename starts with a hex digit, so it isn't an importable dotted
    module path."""
    spec = importlib.util.spec_from_file_location("align_tour_status_enum", _MIGRATION_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestTourListQuerySchema:
    """Test cases for the `TourListQuery` schema."""

    @pytest.mark.parametrize("status", [TourStatus.PLANNED, TourStatus.ACTIVE, TourStatus.COMPLETED])
    def test_each_valid_status_accepted(self, status):
        query = TourListQuery(status=status)
        assert query.status == status

    @pytest.mark.parametrize("status", ["planned", "active", "completed"])
    def test_each_valid_status_string_accepted(self, status):
        query = TourListQuery(status=status)
        assert query.status == TourStatus(status)

    def test_omitted_status_defaults_to_none(self):
        query = TourListQuery()
        assert query.status is None

    def test_explicit_none_status_accepted(self):
        query = TourListQuery(status=None)
        assert query.status is None

    def test_out_of_vocabulary_status_rejected(self):
        with pytest.raises(ValidationError):
            TourListQuery(status="archived")

    def test_wrong_case_status_rejected(self):
        with pytest.raises(ValidationError):
            TourListQuery(status="PLANNED")


class TestTourStatusMigrationAlignment:
    """`TourStatus` (the model's single source of truth) must match the
    values documented by the `tours.status` alignment migration
    character-for-character, per the known migration/model enum casing
    pitfall."""

    def test_model_enum_values_equal_migration_enum_values(self):
        migration = _load_migration_module()

        assert set(migration.tour_status.enums) == {member.value for member in TourStatus}


class TestTourRenameSchema:
    """Test cases for the `TourRename` schema."""

    def test_valid_name_accepted(self):
        rename = TourRename(name="Summer Tour")
        assert rename.name == "Summer Tour"

    def test_name_is_stripped(self):
        rename = TourRename(name="  Summer Tour  ")
        assert rename.name == "Summer Tour"

    def test_name_at_max_length_accepted(self):
        name = "A" * TOUR_NAME_MAX_LENGTH
        rename = TourRename(name=name)
        assert rename.name == name

    def test_name_over_max_length_rejected(self):
        with pytest.raises(ValidationError):
            TourRename(name="A" * (TOUR_NAME_MAX_LENGTH + 1))

    def test_empty_name_rejected(self):
        with pytest.raises(ValidationError):
            TourRename(name="")

    def test_whitespace_only_name_rejected(self):
        with pytest.raises(ValidationError):
            TourRename(name="   ")

    def test_missing_name_rejected(self):
        with pytest.raises(ValidationError):
            TourRename()


class TestTourModelNameValidation:
    """Test cases for the `Tour` model's name validator."""

    def test_model_rejects_invalid_name_on_assignment(self):
        tour = Tour(
            name="Valid Tour",
            artist="The Beatles",
            start_date="2024-06-01",
            end_date="2024-12-31",
        )

        with pytest.raises(ValueError):
            tour.name = ""

        with pytest.raises(ValueError):
            tour.name = "   "

        with pytest.raises(ValueError):
            tour.name = "A" * (TOUR_NAME_MAX_LENGTH + 1)

        with pytest.raises(ValueError):
            Tour(
                name="",
                artist="The Beatles",
                start_date="2024-06-01",
                end_date="2024-12-31",
            )
