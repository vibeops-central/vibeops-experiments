Bookmarks with folders, sharing, a search language and a trash

Signed-in users can save links, sort them into folders, tag them, find them again and share folders with others. All endpoints need a bearer token (401 without a valid one). Except for shared folders, users only ever see their own things: another user's id behaves exactly like one that does not exist (404). Wherever this text says "ignoring case", that holds for all letters, not only A to Z.

A bookmark is returned as JSON with `id`, `url`, `title`, `notes` (string or null), `tags` (list of strings), `folder_id` (or null), `is_archived` (boolean), `created_at` and `updated_at`.

**Create** - `POST /api/v1/bookmarks` returns 201 and the bookmark. A new bookmark is not archived.
- `url` (required): an `http` or `https` URL of at most 2048 characters. Surrounding whitespace is removed; otherwise it is stored and returned exactly as sent.
- `title` (required): 1 to 200 characters after surrounding whitespace is removed.
- `notes` (optional): up to 2000 characters.
- `tags` (optional, default empty): each tag is trimmed and lowercased and must then be 1 to 30 characters. Repeated tags are dropped, keeping the first. At most 10 tags may remain after that.
- `folder_id` (optional, default null, meaning in no folder): one of the user's own folders.
- Anything invalid is a 422, including a folder that is not the user's own.

**No duplicates** - A user cannot have two bookmarks for the same URL, archived ones included, those in the trash not; trying gives 409. Two URLs are the same if they are equal after ignoring the case of the scheme and host, a port that is the default for the scheme (80 for `http`, 443 for `https`), the `#fragment`, and one trailing slash at the end of the path. Path and query are case-sensitive. Different users may save the same URL. When requests arrive at the same moment, this must hold too: exactly one gets the 201.

**Read** - `GET /api/v1/bookmarks/{id}`.

**Update** - `PATCH /api/v1/bookmarks/{id}` changes only the fields that are sent (`url`, `title`, `notes`, `tags`, `folder_id`, `is_archived`), under the same rules as create, and returns the bookmark. `null` clears `notes` or `folder_id`; for any other field it is a 422. The duplicate rule applies here too.

**Trash**
- `DELETE /api/v1/bookmarks/{id}` returns 204 and moves the bookmark to the trash. In the trash it appears nowhere except as described here, and all other requests for it are a 404.
- `GET /api/v1/bookmarks/trash` returns a list of the trashed bookmarks with an extra field `deleted_at`, most recently deleted first.
- `POST /api/v1/bookmarks/{id}/restore` takes it out of the trash, otherwise unchanged, and returns it (200). It is a 409 if the user has saved the same URL again in the meantime, and a 404 if it is not in the trash.
- `DELETE /api/v1/bookmarks/trash/{id}` removes it for good (204).

**Folders** - A folder has `id`, `name` (1 to 100 characters after trimming) and `parent_id` (null at the top level). Two folders with the same parent (or both at the top level) can't have the same name, ignoring case (409). Folders can be nested at most 5 deep, a top-level folder being the first level (409).
- `POST /api/v1/bookmark-folders` with `name` and optionally `parent_id` returns 201 and the folder. A parent that is not the user's own folder is a 422.
- `PATCH /api/v1/bookmark-folders/{id}` with `name`, `parent_id` or both (null moves it to the top level) returns the folder. A folder moves with everything in it. Moving it into itself or into a folder below it is a 409.
- `GET /api/v1/bookmark-folders` returns the user's folders as a tree: a list of top-level folders, each with `id`, `name`, `parent_id`, `count` (its bookmarks that are not archived), `total_count` (the same including all folders below it) and `children` (a list of the same form). Folders side by side are ordered by name, ignoring case.
- `DELETE /api/v1/bookmark-folders/{id}` returns 204 and removes only the folder. The folders and bookmarks directly in it, trashed bookmarks included, move up to its parent (or to the top level, or to no folder). If that would put two folders with the same name side by side, the answer is a 409 and nothing changes.

**Sharing** - `POST /api/v1/bookmark-folders/{id}/shares` with `email` (any letter case) lets another registered user read a folder. It returns 201 with `{"user_id", "email"}`. Someone who does not exist is a 404, oneself a 422, someone it is already shared with a 409. `DELETE /api/v1/bookmark-folders/{id}/shares/{user_id}` returns 204 and ends it (404 if there is none). Only the folder's owner can do this.
- Sharing covers the folder and all folders below it, as the tree is at the moment of each request. The other user can read the bookmarks in them with `GET /api/v1/bookmarks/{id}` and list them with the `folder` filter below. Any attempt to change or delete such a bookmark is a 403.
- `GET /api/v1/bookmark-folders/shared` returns the folders that others have shared directly with the user, as a list of `{"id", "name", "owner_email"}` ordered by name, ignoring case.

**List and search** - `GET /api/v1/bookmarks` returns `{"items": [...], "total": n, "next_cursor": c}`. `total` counts all matches, not just the page. Filters combine; invalid values are a 422.
- `folder`: a folder id, or `none` for bookmarks in no folder. Only bookmarks directly in it match; with `deep=true` also those in all folders below it. It can be an own folder or a shared one, in which case the owner's bookmarks are listed. Any other id is a 404. Without `folder`, all the user's own bookmarks are searched.
- `archived`: `false` (default) shows only bookmarks that are not archived, `true` only archived ones, `all` both.
- `q`: a search. Terms are separated by whitespace, and all of them must match.
  - A word matches if the title or the notes contain it, ignoring case. `"several words"` in double quotes is looked for as it stands, spaces included. Every character is taken literally.
  - `tag:python` matches bookmarks with exactly that tag, ignoring case; `tag:"two words"` works too.
  - `site:example.com` matches if the URL's host is that or ends in `.example.com`, ignoring case.
  - A `-` directly before any of these turns it around: it matches the bookmarks that the term does not match.
  - `OR` in capitals between two terms means that at least one of them matches. It binds tighter than the space: `a b OR c OR d` means a, and at least one of b, c and d. A lowercase `or` is a normal word, and so is `"OR"` in quotes.
  - Other words with a colon, such as `foo:bar`, are normal words. An empty `q` matches everything.
  - It is a 422 if a quote is not closed, if a term has nothing in it (`""`, `-`, `tag:`, `site:`), or if `OR` does not have a term on both sides.
- `sort`: `newest` (default, most recently created first), `oldest`, or `title` (ignoring case; equal titles newest first).
- `limit` (default 20, 1 to 100) and `cursor`. `next_cursor` is a string to send as `cursor` to get the next page, or null when there are no more matches. Going through the pages shows every bookmark that matches all the while exactly once, even if others are added, changed or deleted in between, the last one shown included. A cursor is only valid with the same `folder`, `deep`, `archived`, `q` and `sort` it was made with; anything else is a 422. `limit` may change.

**Tags**
- `GET /api/v1/bookmarks/tags` returns `[{"tag": "python", "count": 3}, ...]` for the user's bookmarks that are not archived, highest count first, ties in alphabetical order.
- `POST /api/v1/bookmarks/tags/rename` with `from` and `to`, cleaned up and checked like any tag, renames a tag on all the user's bookmarks, archived and trashed ones included, and returns `{"changed": n}`. The new name takes the old one's place in the list. A bookmark that already has the new tag keeps it once, at whichever of the two places comes first. If the two are the same it is a 422; if no bookmark has the old tag, a 404.

**Import** - `POST /api/v1/bookmarks/import` with `{"bookmarks": [...]}` (1 to 200 entries, each like the body of create) saves many at once and returns 200 with `{"created": n, "results": [...]}`, one result per entry in the same order. The entries are handled one after the other as if they were created singly: `{"status": "created", "id": ...}`, or `{"status": "duplicate", "id": ...}` with the id of the bookmark that is already there, or `{"status": "invalid", "id": null}`. One bad entry does not stop the others.
