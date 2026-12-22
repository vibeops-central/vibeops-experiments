# Do the hidden tests work?

Made by `validate.py`; no model involved. A solution "works" only if every hidden test passes.

| Task | Solution | Hidden tests passed | Failing tests |
|---|---|---|---|
| bookmarks | good solution | 29 of 29 | none |
| bookmarks | no feature at all | 1 of 29 | `test_archived_bookmark_still_blocks_duplicates`, `test_archived_filter_and_combined_total`, `test_bad_list_parameters`, `test_bad_url_rejected` and 24 more |
| bookmarks | Fragment and trailing slash are not ignored | 27 of 29 | `test_equivalent_urls_conflict`, `test_patch_url_duplicate_rule` |
| bookmarks | Whole URL lowercased for comparison | 28 of 29 | `test_different_urls_do_not_conflict` |
| bookmarks | Other users' bookmarks can be read | 28 of 29 | `test_other_users_bookmarks_are_invisible` |
| bookmarks | Any tag matches instead of all | 28 of 29 | `test_tag_filter_needs_every_tag` |
| bookmarks | Total counts only the page | 28 of 29 | `test_list_is_newest_first_and_paged_with_full_total` |
| bookmarks | Search treats % and _ as wildcards | 28 of 29 | `test_search_is_literal` |
| bookmarks | Tag limit applied before removing repeats | 28 of 29 | `test_ten_tag_limit_applies_after_deduplication` |
| bookmarks | Archived bookmarks counted in tag counts | 28 of 29 | `test_tag_counts_order_and_archived` |
| bookmarks | Null accepted for any field in PATCH | 28 of 29 | `test_patch_null_clears_notes_only` |
| bookmarks | PATCH does not check for duplicates | 28 of 29 | `test_patch_url_duplicate_rule` |
| rooms | good solution | 33 of 33 | none |
| rooms | no feature at all | 1 of 33 | `test_attendees_within_capacity`, `test_availability_errors_and_past_days`, `test_availability_merges_and_skips_empty_gaps`, `test_availability_uses_the_rooms_day` and 28 more |
| rooms | Touching bookings conflict | 27 of 33 | `test_availability_merges_and_skips_empty_gaps`, `test_overlap_compares_instants_not_text`, `test_overlaps`, `test_reschedule_follows_the_rules` and 2 more |
| rooms | Opening hours checked in UTC | 29 of 33 | `test_availability_uses_the_rooms_day`, `test_opening_hours_follow_daylight_saving`, `test_opening_hours_when_local_day_spans_two_utc_days`, `test_works_on_migrated_database` |
| rooms | Cancelled bookings still block | 31 of 33 | `test_availability_merges_and_skips_empty_gaps`, `test_cancel_frees_the_slot` |
| rooms | Booking conflicts with itself when moved | 32 of 33 | `test_reschedule_end_keeps_start_and_ignores_itself` |
| rooms | Limit counts cancelled bookings | 32 of 33 | `test_three_upcoming_bookings_per_user` |
| rooms | Anyone can change a booking | 32 of 33 | `test_only_the_booker_can_change_it` |
| rooms | Every cancellation is late | 31 of 33 | `test_cancel_frees_the_slot`, `test_late_cancellation` |
| rooms | Availability lists empty gaps | 31 of 33 | `test_availability_merges_and_skips_empty_gaps`, `test_availability_when_full_or_empty` |
| rooms | Moving the start changes the length | 29 of 33 | `test_reschedule_follows_the_rules`, `test_reschedule_start_keeps_length`, `test_reschedule_works_at_the_limit`, `test_works_on_migrated_database` |
| rooms | Quarter-hour rule ignores seconds | 32 of 33 | `test_quarter_hours_only` |
| expenses | good solution | 39 of 39 | none |
| expenses | no feature at all | 0 of 39 | `test_adding_members_errors`, `test_balances_as_of_a_day`, `test_deleted_expense_is_gone`, `test_equal_split_leftover_goes_to_first_entries` and 35 more |
| expenses | Leftover cents go to the first entries, not the largest fraction | 37 of 39 | `test_percent_split`, `test_shares_leftover_goes_to_largest_fraction` |
| expenses | Percentages computed in floating point | 38 of 39 | `test_percent_split_ties_are_exact` |
| expenses | Percentages checked in floating point | 38 of 39 | `test_percent_split` |
| expenses | Replay returns the expense as it is now | 38 of 39 | `test_retry_after_change_or_delete` |
| expenses | Keys shared between users | 38 of 39 | `test_keys_are_separate_per_user_group_and_endpoint` |
| expenses | Settlement may exceed what the receiver is owed | 37 of 39 | `test_settlement_limited_by_what_is_owed_to_receiver`, `test_settlement_limits` |
| expenses | No version check | 38 of 39 | `test_replace_needs_current_version` |
| expenses | Expenses with former members can be changed | 38 of 39 | `test_expenses_with_former_members_are_frozen` |
| expenses | Members can leave with a balance | 38 of 39 | `test_removing_members_rules` |
| expenses | Balances ignore as_of for settlements | 38 of 39 | `test_balances_as_of_a_day` |
| expenses | Transfers follow joining order, not size | 37 of 39 | `test_transfers_match_largest_debt_with_largest_credit`, `test_transfers_reorder_after_each_step` |
| bookmarks_v2 | good solution | 36 of 36 | none |
| bookmarks_v2 | no feature at all | 0 of 36 | `test_create`, `test_cursor_belongs_to_its_search`, `test_deleting_a_folder_can_clash`, `test_deleting_a_folder_moves_its_content_up` and 32 more |
| bookmarks_v2 | No lock between simultaneous requests | 35 of 36 | `test_simultaneous_creates_give_one_bookmark` |
| bookmarks_v2 | Default port counts as a difference | 35 of 36 | `test_same_url` |
| bookmarks_v2 | OR binds looser than the space | 35 of 36 | `test_search_or` |
| bookmarks_v2 | site: matches the end of any host | 34 of 36 | `test_search_not`, `test_search_site` |
| bookmarks_v2 | Restoring ignores a new bookmark for the same URL | 35 of 36 | `test_restore_conflicts_with_a_new_bookmark` |
| bookmarks_v2 | Depth checked without the folders below | 35 of 36 | `test_folder_depth` |
| bookmarks_v2 | A folder clashes with the one being deleted | 35 of 36 | `test_deleting_a_folder_moves_its_content_up` |
| bookmarks_v2 | Shared bookmarks answer 404 to changes | 35 of 36 | `test_shared_bookmarks_are_read_only` |
| bookmarks_v2 | Only the shared folder itself is readable | 34 of 36 | `test_sharing_follows_the_tree`, `test_sharing_gives_read_access_below` |
| bookmarks_v2 | The cursor is an offset | 33 of 36 | `test_paging`, `test_paging_while_things_change`, `test_paging_with_equal_titles` |
| bookmarks_v2 | The cursor works with any search | 35 of 36 | `test_cursor_belongs_to_its_search` |
| bookmarks_v2 | Renaming a tag skips the trash | 34 of 36 | `test_rename_tag`, `test_works_on_migrated_database` |
| bookmarks_v2 | Equal titles can be skipped between pages | 35 of 36 | `test_paging_with_equal_titles` |
| rooms_v2 | good solution | 49 of 49 | none |
| rooms_v2 | no feature at all | 0 of 49 | `test_a_closure_can_free_time_around_it`, `test_a_series_counts_once_towards_the_limit`, `test_an_entry_that_does_not_fit_does_not_block_others`, `test_availability` and 45 more |
| rooms_v2 | No lock between simultaneous requests | 47 of 49 | `test_simultaneous_bookings_of_one_time`, `test_simultaneous_bookings_respect_the_limit` |
| rooms_v2 | Overnight periods ignore the day they started | 46 of 49 | `test_availability_overnight_lists_the_whole_period`, `test_overnight_opening_belongs_to_the_day_it_starts`, `test_round_the_clock_room_is_a_new_period_each_day` |
| rooms_v2 | Series repeat in UTC | 46 of 49 | `test_reschedule_following_uses_local_time`, `test_series_keeps_local_time_across_a_clock_change`, `test_series_start_in_the_skipped_hour` |
| rooms_v2 | Every booking of a series counts towards the limit | 48 of 49 | `test_a_series_counts_once_towards_the_limit` |
| rooms_v2 | Later bookings move by elapsed time, not local time | 48 of 49 | `test_reschedule_following_uses_local_time` |
| rooms_v2 | Later bookings keep their own length | 47 of 49 | `test_reschedule_following_gives_all_the_new_length`, `test_reschedule_following_moves_later_ones_only` |
| rooms_v2 | Moving bookings block each other | 47 of 49 | `test_moved_bookings_do_not_block_each_other`, `test_reschedule_following_gives_all_the_new_length` |
| rooms_v2 | Closing a room does not look at the waiting list | 48 of 49 | `test_a_closure_can_free_time_around_it` |
| rooms_v2 | The first waiting entry that can't be booked blocks the rest | 45 of 49 | `test_an_entry_that_does_not_fit_does_not_block_others`, `test_series_changes_free_time_for_waiting_users`, `test_several_entries_can_be_booked_at_once`, `test_waiting_users_at_their_limit_are_passed_over` |
| rooms_v2 | Waiting users are booked beyond their limit | 48 of 49 | `test_waiting_users_at_their_limit_are_passed_over` |
| rooms_v2 | Closures counted as late cancellations | 48 of 49 | `test_closure_is_never_a_late_cancellation` |
| rooms_v2 | Overlapping closures shorten each other in availability | 48 of 49 | `test_availability` |
| rooms_v2 | Only the first occurrence is checked against the opening hours | 48 of 49 | `test_series_time_rule_checked_for_every_occurrence` |
| expenses_v2 | good solution | 43 of 43 | none |
| expenses_v2 | no feature at all | 0 of 43 | `test_balances_as_of_a_day`, `test_closing_the_books`, `test_conversion_rounds_half_up`, `test_deleted_expense_is_gone` and 39 more |
| expenses_v2 | No lock between simultaneous requests | 41 of 43 | `test_simultaneous_retries_create_one_expense`, `test_simultaneous_settlements_stay_within_what_is_owed` |
| expenses_v2 | Conversion rounds halves to even | 42 of 43 | `test_conversion_rounds_half_up` |
| expenses_v2 | Conversion in floating point | 42 of 43 | `test_conversion_rounds_half_up` |
| expenses_v2 | Each item is rounded on its own | 42 of 43 | `test_itemised_bill_rounds_once_at_the_end` |
| expenses_v2 | Leftover cents go to the first in the list | 41 of 43 | `test_equal_and_shares`, `test_exact_split_in_another_currency` |
| expenses_v2 | Payers who left do not freeze an expense | 40 of 43 | `test_expenses_with_former_members_are_frozen`, `test_transfer_ties_go_to_whoever_joined_first`, `test_transfers` |
| expenses_v2 | An expense can be moved out of a closed period | 42 of 43 | `test_nothing_changes_in_a_closed_period` |
| expenses_v2 | Reverting ignores the current date | 42 of 43 | `test_reverting_respects_closed_periods` |
| expenses_v2 | Reverting ignores who has left | 42 of 43 | `test_revert_needs_everyone_present` |
| expenses_v2 | Closed books checked before a retry is recognised | 42 of 43 | `test_retry_returns_the_first_response` |
| expenses_v2 | Settlements can be dated in a closed period | 42 of 43 | `test_nothing_changes_in_a_closed_period` |
| expenses_v2 | Statement leaves out lines that change nothing | 42 of 43 | `test_statement_payer_and_sharer_and_zero_lines` |
| expenses_v2 | Statement opening balance includes the first day | 41 of 43 | `test_statement`, `test_statement_errors_and_agreement_with_balances` |

**All as expected: yes.**
