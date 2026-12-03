import pytest
from unittest.mock import patch
import click
from click._termui_impl import ProgressBar


def test_progressbar_eta_smoothing_validation():
    with pytest.raises(ValueError, match="eta_smoothing must be between 0.0 and 1.0"):
        click.progressbar(length=10, eta_smoothing=-0.1)
    
    with pytest.raises(ValueError, match="eta_smoothing must be between 0.0 and 1.0"):
        click.progressbar(length=10, eta_smoothing=1.1)
        
    # Should not raise
    with click.progressbar(length=10, eta_smoothing=0.0):
        pass
    with click.progressbar(length=10, eta_smoothing=1.0):
        pass


def test_progressbar_forwards_eta_smoothing():
    with click.progressbar(length=10, eta_smoothing=0.75) as bar:
        assert bar.eta_smoothing == 0.75
        assert bar.last_step_time == 0.0
        assert bar.avg_time_per_iteration == 0.0


def test_progressbar_eta_smoothing_initialization():
    bar = ProgressBar(iterable=None, length=10, eta_smoothing=0.5)
    assert bar.eta_smoothing == 0.5
    assert bar.last_step_time == 0.0
    assert bar.avg_time_per_iteration == 0.0
    assert bar.time_per_iteration == 0.0

    bar_zero = ProgressBar(iterable=None, length=10, eta_smoothing=0.0)
    assert bar_zero.eta_smoothing == 0.0
    assert bar_zero.last_step_time == 0.0
    assert bar_zero.avg_time_per_iteration == 0.0
    assert bar_zero.time_per_iteration == 0.0


@patch("time.time")
def test_progressbar_eta_smoothing_calculation(mock_time):
    mock_time.return_value = 1000.0
    bar = ProgressBar(iterable=None, length=10, eta_smoothing=0.5)
    
    # First step, 2 seconds elapsed
    mock_time.return_value = 1002.0
    bar.make_step(1)
    
    assert bar.last_step_time == 2.0
    assert bar.avg_time_per_iteration == 1.0
    assert bar.time_per_iteration == 1.0
    
    # Second step, 6 seconds elapsed
    mock_time.return_value = 1008.0
    bar.make_step(1)
    
    assert bar.last_step_time == 6.0
    assert bar.avg_time_per_iteration == 3.5
    assert bar.time_per_iteration == 3.5


@patch("time.time")
def test_progressbar_eta_smoothing_zero_default(mock_time):
    mock_time.return_value = 1000.0
    bar = ProgressBar(iterable=None, length=10, eta_smoothing=0.0)
    
    # First step, 2 seconds elapsed
    mock_time.return_value = 1002.0
    bar.make_step(1)
    
    assert bar.time_per_iteration == 2.0
    
    # Second step, 6 seconds elapsed
    mock_time.return_value = 1008.0
    bar.make_step(1)
    
    # Default behavior:
    # step 1: (1002 - 1000) / 1 = 2.0
    # step 2: (1008 - 1000) / 2 = 4.0
    # avg = [2.0, 4.0]
    # time_per_iteration = 3.0
    assert bar.time_per_iteration == 3.0


@patch("time.time")
def test_progressbar_eta_smoothing_one(mock_time):
    mock_time.return_value = 1000.0
    bar = ProgressBar(iterable=None, length=10, eta_smoothing=1.0)
    
    mock_time.return_value = 1002.0
    bar.make_step(1)
    assert bar.time_per_iteration == 2.0
    
    mock_time.return_value = 1008.0
    bar.make_step(1)
    assert bar.time_per_iteration == 6.0


@patch("time.time")
def test_progressbar_eta_smoothing_less_than_one_second(mock_time):
    mock_time.return_value = 1000.0
    bar = ProgressBar(iterable=None, length=10, eta_smoothing=0.5)
    
    # Advance by 0.5 seconds (less than 1.0s threshold)
    mock_time.return_value = 1000.5
    bar.make_step(1)
    
    # Should not update ETA
    assert bar.last_step_time == 0.0
    assert bar.avg_time_per_iteration == 0.0
    assert bar.time_per_iteration == 0.0
