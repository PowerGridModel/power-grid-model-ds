# SPDX-FileCopyrightText: Contributors to the Power Grid Model project <powergridmodel@lfenergy.org>
#
# SPDX-License-Identifier: MPL-2.0

"""Tests for IdTracker."""

from copy import deepcopy

import pytest

from power_grid_model_ds._core.model.containers._id_tracker import IdTracker


def test_empty_init():
    tracker = IdTracker()
    assert tracker.ids == set()
    assert tracker.max_id == 0


def test_init_from_set():
    tracker = IdTracker({1, 5, 3})
    assert tracker.ids == {1, 3, 5}
    assert tracker.max_id == 5


def test_init_copies_input_set():
    ids = {1, 2, 3}
    tracker = IdTracker(ids)
    ids.add(99)
    assert tracker.ids == {1, 2, 3}
    assert tracker.max_id == 3


def test_add_higher_ids():
    tracker = IdTracker({1, 2})
    tracker.add({5, 7})
    assert tracker.ids == {1, 2, 5, 7}
    assert tracker.max_id == 7


def test_add_lower_ids():
    tracker = IdTracker({10, 20})
    tracker.add({3, 4})
    assert tracker.ids == {3, 4, 10, 20}
    assert tracker.max_id == 20


def test_add_empty_set():
    tracker = IdTracker({1, 2})
    tracker.add(set())
    assert tracker.ids == {1, 2}
    assert tracker.max_id == 2


def test_add_with_max_new_id():
    tracker = IdTracker({1})
    tracker.add({2, 3}, max_new_id=100)
    assert tracker.ids == {1, 2, 3}
    assert tracker.max_id == 100


class TestDeepcopy:
    @pytest.fixture
    def tracker(self) -> IdTracker:
        return IdTracker({1, 2, 3})

    def test_deepcopy_keeps_ids_and_cached_max_independent(self, tracker: IdTracker):
        tracker.add(set(), max_new_id=100)

        # When I deepcopy the tracker
        copied = deepcopy(tracker)

        # Then we expect independent IDs and the same cached maximum
        assert copied == tracker
        assert copied.ids is not tracker.ids
        assert copied.max_id == 100

        # When I add an ID to the copy
        copied.add({200})

        # Then we expect the original tracker to remain unchanged
        assert tracker.ids == {1, 2, 3}
        assert tracker.max_id == 100
        assert copied.ids == {1, 2, 3, 200}
        assert copied.max_id == 200

    def test_deepcopy_preserves_shared_ids(self, tracker: IdTracker):
        # When I deepcopy the IDs before the tracker in the same operation
        copied_ids, copied_tracker = deepcopy((tracker.ids, tracker))

        # Then we expect the tracker to reuse the existing copy from the memo
        assert copied_ids is not tracker.ids
        assert copied_tracker.ids is copied_ids

    def test_deepcopy_preserves_subclass_state(self):
        class ExtendedIdTracker(IdTracker):
            def __init__(self) -> None:
                super().__init__({1, 2, 3})
                self.extra_state = [1]
                self.owner = self

        tracker = ExtendedIdTracker()

        # When I deepcopy a tracker with additional state and a self-reference
        copied = deepcopy(tracker)

        # Then we expect independent state and the self-reference to point to the copy
        assert isinstance(copied, ExtendedIdTracker)
        assert copied.extra_state == tracker.extra_state
        assert copied.extra_state is not tracker.extra_state
        assert copied.owner is copied

        # When I mutate the copied state, the original state remains unchanged
        copied.extra_state.append(2)
        assert tracker.extra_state == [1]
