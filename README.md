# maxpmx.github.io

My home page, https://maxpmx.github.io/. It is one HTML file and one stylesheet,
with no build step and no JavaScript.

## Files

- `index.html` holds all the text. To add a paper or a talk, copy an existing
  `<li>` and change it. Update the date in the footer and in `sitemap.xml`.
- `style.css` is the layout. The page has a narrow left margin for the photo
  and the section names, and a text column. On a phone it becomes one column.
  Dark mode follows the system setting.
- `assets/research-overview.svg` is the figure in the Research section, and
  `assets/research-overview-tall.svg` is the same figure stacked for phones.
  Both come from `scripts/make_figure.py`:

  ```bash
  python3 scripts/make_figure.py
  ```

  The script needs only the Python standard library. The cells are placed from
  a fixed random seed, so rerunning it gives the same picture. Colors, labels
  and the layout of each panel are near the top of each `panel_*` function. If
  the height of a figure changes, update the `height` attributes in `index.html`.
- `assets/minxing-pang.jpg` is the portrait on the page, resized from
  `assets/minxing-pang.png`.
- `assets/cv.pdf` is the public CV, compiled from `assets/cv-public-source.tex`
  with `pdflatex`. It leaves out my phone number and my references' addresses.

## Preview

```bash
python3 -m http.server 8000 --bind 127.0.0.1
```

Then open http://127.0.0.1:8000.

## Deploy

GitHub Pages serves the root of the `master` branch, so a push to `master`
publishes the site.
