# maxpmx.github.io

My home page, https://maxpmx.github.io/. Plain HTML, CSS and one small script,
with no build step and nothing loaded from other sites.

## Files

- `index.html` holds all the text, in four sections that show as tabs: About,
  Research, Publications and Talks. To add a paper or a talk, copy an existing
  `<li>` and change it. Update the date in the footer and in `sitemap.xml`.
- `style.css` is the layout and the day colors. `night.css` is the night colors.
- `site.js` runs the tabs, the theme switch and the research overview figure.
  Without it the four sections show one after another.
- `scripts/make_figure.py` draws the figures and writes them into `index.html`:

  ```bash
  python3 scripts/make_figure.py
  ```

  Each figure sits between two comments, such as `<!--fig:lens-->` and
  `<!--/fig:lens-->`. The script replaces what is between them, so do not edit
  those long lines by hand. It needs only the Python standard library, and it
  places the cells from fixed random seeds, so rerunning it gives the same
  pictures.
- `assets/minxing-pang.jpg` is the portrait on the page, resized from
  `assets/minxing-pang.png`.
- `assets/cv.pdf` is the public CV, compiled from `assets/cv-public-source.tex`
  with `pdflatex`. It leaves out my phone number and my references' addresses.

## Day and night

The switch in the top bar has three settings. Auto follows the system: the page
loads `night.css` only when the device is in dark mode, and changes with it.
Day and Night override that and are remembered in the browser. The figures are
inline SVG and take their colors from the same variables as the page, so they
change with the theme. The H&E pictures are dimmed a little at night.

## The research overview figure

It is one piece of tissue drawn four times over the same cells: the H&E stain,
a fluorescence image, the cells outlined by type, and the cells colored by
neighborhood. The four drawings are stacked, and `style.css` shows a slanted
band of each (`.lens-view`). Clicking a view moves the three cuts between the
bands; their positions are the `cuts` table in `site.js`.

## Preview

```bash
python3 -m http.server 8000 --bind 127.0.0.1
```

Then open http://127.0.0.1:8000.

## Deploy

GitHub Pages serves the root of the `master` branch, so a push to `master`
publishes the site.
