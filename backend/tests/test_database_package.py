"""
Tests for database package imports and lazy function delegation.
Verifies that circular imports are resolved and functions work correctly.
"""

import os
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest


# Add backend to path
backend_path = Path(__file__).parent.parent
sys.path.insert(0, str(backend_path))


@pytest.fixture(autouse=True)
def set_test_database_url(monkeypatch):
    """Set a test DATABASE_URL before any backend imports."""
    monkeypatch.setenv('DATABASE_URL', 'sqlite:///./test_pharma.db')


@pytest.fixture
def clear_database_modules():
    """Clear any cached database modules that may have been mocked by other tests."""
    # Clean up all modules that IPFS tests mock globally
    mocked_modules = [
        'backend.database',
        'backend.database.config',
        'backend.database.database',
        'backend.database.init_db',
        'backend.database.seed',
        'backend.models',
        'backend.models.__init__',
        'backend.models.batch',
        'backend.models.user',
        'backend.models.medicine',
        'backend.models.batch',
        'backend.models.telemetry',
        'backend.models.alert',
        'backend.models.audit_log',
        'backend.models.blockchain_transaction',
        'backend.models.redistribution_request',
        'backend.models.redistribution_suggestion',
        'backend.models.iot_device',
        'backend.models.dose_usage',
        'backend.models.batch_transfer',
        'backend.models.batch_blockchain_registration_event',
        'dotenv',
    ]
    for mod in mocked_modules:
        if mod in sys.modules:
            del sys.modules[mod]
    yield
    # Cleanup after test
    for mod in mocked_modules:
        if mod in sys.modules:
            del sys.modules[mod]


class TestDatabasePackageImports:
    """Test that database package imports work without circular import errors."""

    def test_database_package_imports(self, clear_database_modules):
        """Test that all expected exports are available from backend.database."""
        from backend.database import (
            engine,
            SessionLocal,
            Base,
            get_db,
            DATABASE_URL,
            init_db,
            seed_db,
        )

        # Verify all expected exports exist
        assert engine is not None
        assert SessionLocal is not None
        assert Base is not None
        assert get_db is not None
        assert DATABASE_URL is not None
        assert init_db is not None
        assert seed_db is not None

    def test_database_all_exports(self, clear_database_modules):
        """Test that __all__ contains expected exports."""
        from backend.database import __all__

        expected = [
            "engine",
            "SessionLocal",
            "Base",
            "get_db",
            "DATABASE_URL",
            "init_db",
            "seed_db",
        ]
        assert __all__ == expected

    def test_init_db_lazy_import(self, clear_database_modules):
        """Test that init_db delegates to the actual implementation."""
        # Import the package to get the lazy wrapper
        from backend.database import init_db

        # Now patch the implementation module's function
        import backend.database.init_db as init_db_module
        with patch.object(init_db_module, 'init_db') as mock_init_db_impl:
            init_db()
            mock_init_db_impl.assert_called_once()

    def test_seed_db_lazy_import(self, clear_database_modules):
        """Test that seed_db delegates to the actual implementation."""
        mock_db = MagicMock()
        from backend.database import seed_db

        import backend.database.seed as seed_module
        with patch.object(seed_module, 'seed_db') as mock_seed_db_impl:
            seed_db(mock_db)
            mock_seed_db_impl.assert_called_once_with(mock_db)

    def test_models_import_after_database(self, clear_database_modules):
        """Test that models can be imported after database package."""
        from backend.database import engine, SessionLocal, Base
        from backend.models import User, Medicine, Batch, Telemetry

        assert User is not None
        assert Medicine is not None
        assert Batch is not None
        assert Telemetry is not None

    def test_database_import_after_models(self, clear_database_modules):
        """Test that database can be imported after models (reverse order)."""
        from backend.models import User, Medicine, Batch
        from backend.database import engine, SessionLocal, Base

        assert engine is not None
        assert SessionLocal is not None
        assert Base is not None

    def test_multiple_calls_use_lazy_import(self, clear_database_modules):
        """Test that multiple calls to lazy functions work correctly."""
        from backend.database import init_db

        import backend.database.init_db as init_db_module
        with patch.object(init_db_module, 'init_db') as mock_init_db_impl:
            init_db()
            init_db()
            init_db()
            assert mock_init_db_impl.call_count == 3

    def test_seed_db_multiple_calls(self, clear_database_modules):
        """Test that multiple calls to seed_db work correctly."""
        mock_db = MagicMock()
        with patch('backend.database.seed.seed_db') as mock_seed_db_impl:
            from backend.database import seed_db
            seed_db(mock_db)
            seed_db(mock_db)
            assert mock_seed_db_impl.call_count == 2

    def test_function_signatures_preserved(self, clear_database_modules):
        """Test that function signatures are preserved."""
        import inspect
        from backend.database import init_db, seed_db

        # init_db should take no arguments
        init_sig = inspect.signature(init_db)
        assert len(init_sig.parameters) == 0

        # seed_db should take one argument (db)
        seed_sig = inspect.signature(seed_db)
        assert len(seed_sig.parameters) == 1
        assert 'db' in seed_sig.parameters

    def test_no_eager_import_of_init_db_seed_db(self, clear_database_modules):
        """Test that init_db and seed_db modules are not eagerly imported."""
        import sys

        # Import database package
        import backend.database

        # Check that init_db and seed modules were NOT imported
        assert 'backend.database.init_db' not in sys.modules
        assert 'backend.database.seed' not in sys.modules

        # Now call the functions - they should trigger lazy import
        # We don't patch here because the real implementation would connect to DB
        # Just verify that the modules get imported after calling the wrappers
        backend.database.init_db()

        # Now the init_db module should be imported
        assert 'backend.database.init_db' in sys.modules


class TestDatabaseModelsNoCircularImport:
    """Test that importing models doesn't cause circular import issues."""

    def test_import_all_models(self, clear_database_modules):
        """Test importing all model classes."""
        from backend.models import (
            User,
            Medicine,
            Batch,
            Telemetry,
            Alert,
            AuditLog,
            BlockchainTransaction,
            RedistributionSuggestion,
            RedistributionRequest,
            IoTDevice,
            DoseUsage,
            BatchTransfer,
            BatchBlockchainRegistrationEvent,
        )

        # All should be available
        assert User is not None
        assert Medicine is not None
        assert Batch is not None
        assert Telemetry is not None
        assert Alert is not None
        assert AuditLog is not None
        assert BlockchainTransaction is not None
        assert RedistributionSuggestion is not None
        assert RedistributionRequest is not None
        assert IoTDevice is not None
        assert DoseUsage is not None
        assert BatchTransfer is not None
        assert BatchBlockchainRegistrationEvent is not None

    def test_model_inherits_from_base(self, clear_database_modules):
        """Test that models properly inherit from SQLAlchemy Base."""
        from backend.database import Base
        from backend.models import User, Medicine, Batch

        assert issubclass(User, Base)
        assert issubclass(Medicine, Base)
        assert issubclass(Batch, Base)