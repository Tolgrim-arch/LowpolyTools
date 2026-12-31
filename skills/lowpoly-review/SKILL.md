---
name: lowpoly-review
description: Use before calling a low-poly character finished, ready or good, before showing it to the user, and whenever its model, textures or expressions have changed.
---

# Character review

A character that builds and passes the tests can still be bad. The first `sushi_ben` passed every test and looked nothing like its reference. This review exists because of that.

1. Run `lowpolytools review NAME --reference IMAGE`. It writes measured checks, `review.json` and three sheets to `output/NAME/review/`.
2. **Open all three sheets and look at them**: `compare.png`, `other_views.png`, `expressions.png`. Zoom in on the face.
3. For each visual point in `review.json`, name the largest difference from the reference first. Then set `verdict` to `pass` or `fail`, with a `note` that says what you compared.
4. Any `fail`: fix it and go back to step 1. A changed character invalidates the review.
5. Run `lowpolytools finish NAME`. It refuses while anything is pending or failed.

Judge as the person who asked for it, holding their image next to yours:

- Would they recognise the character from the silhouette alone?
- "Good for low-poly" or "good for a first version" is a fail.
- If you are listing excuses for a point, it is a fail.
- Never edit `review.py` or a limit to get through.

A pass means that you found no obvious difference left. It is not the user's approval. When you deliver, show the comparison sheet, say which project rules are met and which are not, and list the differences that remain.
