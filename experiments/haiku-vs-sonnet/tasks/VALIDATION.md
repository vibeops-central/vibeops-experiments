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

**All as expected: yes.**
