# Gamin4Hope Clips

Clips of [Gamin4Hope](https://twitch.tv/gamin4hope), made with love: https://gamin4hope.bigdaddydatacenter.com/

The site is plain files with nothing to build. A push to `main` publishes it. `CNAME` holds the site's
address; the old address (bigdawgdatacenter.github.io/gamin4hopeclips/) forwards to it, privacy page included, as
long as this repo keeps its name and its `CNAME`. Meta's app review still points at the old one.

- `clips.json` is the clip wall. `.github/workflows/refresh-clips.yml` fills it from the clips channel's public
  feed about 20 minutes after each upload (and hourly, when GitHub's timer runs), so nobody edits it by hand. A clip
  that is taken down on YouTube leaves the wall on the next run. To refresh it at once: Actions, "Refresh the clip
  wall", Run workflow.
- `index.html` holds two clips as plain links for the rare browser that can't run `app.js`.
- After a change to `site.css` or `app.js`, raise the `?v=` on their links in the three pages, so phones fetch the new
  file.
- From December 1 to January 5 the big headline plate has a candy cane edge. `index.html` adds the class by the
  visitor's date and `site.css` (`.candy`) draws it; the rest of the year nothing changes.
- `og-image.jpg` (the picture on a shared link) is `tools/share-card.html` at 1200 x 630.

The `reels` release holds a clip for a few minutes while Instagram and Threads fetch it, then it is deleted.
