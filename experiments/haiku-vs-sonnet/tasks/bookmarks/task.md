Bookmarks

Signed-in users can save links, tag them and find them again. All endpoints live under `/api/v1/bookmarks` and need a bearer token (401 without a valid one). Users only ever see their own bookmarks: another user's bookmark id behaves exactly like one that does not exist (404).

A bookmark is returned as JSON with `id`, `url`, `title`, `notes` (string or null), `tags` (list of strings), `is_archived` (boolean), `created_at` and `updated_at`.

**Create** - `POST /api/v1/bookmarks` returns 201 and the bookmark. A new bookmark is not archived.
- `url` (required): an `http` or `https` URL of at most 2048 characters. Surrounding whitespace is removed; otherwise it is stored and returned exactly as sent.
- `title` (required): 1 to 200 characters after surrounding whitespace is removed.
- `notes` (optional): up to 2000 characters.
- `tags` (optional, default empty): each tag is trimmed and lowercased and must then be 1 to 30 characters. Repeated tags are dropped, keeping the first. At most 10 tags may remain after that.
- Anything invalid is a 422.

**No duplicates** - A user cannot have two bookmarks for the same URL, archived ones included; trying gives 409. Two URLs are the same if they are equal after ignoring the case of the scheme and host, ignoring the `#fragment`, and ignoring one trailing slash at the end of the path. Path and query are case-sensitive. Different users may save the same URL.

**List** - `GET /api/v1/bookmarks` returns `{"items": [...], "total": n, "skip": s, "limit": l}`, newest first. `total` counts all matches, not just the page. Filters combine:
- `tag`: may be repeated; only bookmarks that have all the given tags match. Matching ignores case and surrounding whitespace, and is on whole tags.
- `q`: only bookmarks whose title or notes contain this text, ignoring case. Every character is matched literally.
- `archived`: `false` (default) shows only bookmarks that are not archived, `true` only archived ones, `all` both.
- `skip` (default 0, minimum 0) and `limit` (default 20, 1 to 100). Out-of-range values are a 422.

**Read** - `GET /api/v1/bookmarks/{id}`.

**Update** - `PATCH /api/v1/bookmarks/{id}` changes only the fields that are sent (`url`, `title`, `notes`, `tags`, `is_archived`), under the same rules as create, and returns the bookmark. Sending `notes: null` clears the notes; `null` for any other field is a 422. The duplicate rule applies here too.

**Delete** - `DELETE /api/v1/bookmarks/{id}` returns 204.

**Tag counts** - `GET /api/v1/bookmarks/tags` returns `[{"tag": "python", "count": 3}, ...]` for the user's bookmarks that are not archived, highest count first, ties in alphabetical order.
