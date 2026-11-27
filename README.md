# gauthiercler.github.io (Hugo)

Personal blog built with [Hugo](https://gohugo.io/) and the
[PaperMod](https://github.com/adityatelange/hugo-PaperMod) theme, styled after
[Lil'Log](https://lilianweng.github.io/).

## Run locally

```bash
git submodule update --init --recursive   # fetch the PaperMod theme
python3 scripts/bib2json.py               # only after editing a .bib file
hugo server                               # http://localhost:1313
```

## Layout

| Path | What |
|---|---|
| `hugo.toml` | Site config: menu, home intro, social icons, analytics, math |
| `content/posts/<YYYY-MM-DD-slug>/index.md` | A post, with its images next to it |
| `content/about.md`, `content/publications.md` | Static pages |
| `bibliography/publications.bib` | Your papers → Publications page |
| `bibliography/<name>.bib` | References for a post (`bibliography: "<name>"` in its front matter) |
| `scripts/bib2json.py` | Converts `bibliography/*.bib` into `data/` (also run by CI) |
| `layouts/` | Overrides and shortcodes on top of PaperMod |
| `assets/css/extended/custom.css` | Style tweaks (figure captions, side notes, math overflow, references, publications) |

## Writing a post

```markdown
---
title: "My post"
date: 2026-12-01
tags: ["side-channel"]
summary: "One or two sentences shown on the home page."
bibliography: "my-post"        # uses bibliography/my-post.bib
citekey: "cler2026mypost"      # key of the BibTeX entry in the Citation box
---

Inline math $x^2$ and display math:

$$
\hat{y} = \arg\max_y p(y \mid \mathbf{x})
$$

A citation {{< cite "chari_template" >}} or several {{< cite "key1" "key2" >}}.

{{% aside %}}A side note, shown in the right margin on wide screens.{{% /aside %}}

{{< figure src="plot.png" align="center" caption="(Image source: [Author 2024](https://...))" >}}

## Citation

{{< citation >}}

## References

{{< references >}}
```

`{{< references >}}` lists the entries cited in the post, numbered in order of
first citation (`{{< references all=true >}}` lists the whole `.bib` file).
Math is typeset in the browser by MathJax 3 (as on Lil'Log), configured in
`layouts/_partials/extend_head.html`. Set `math: false` in a post's front matter
to skip loading it.

## Deploy

`.github/workflows/hugo.yml` builds and publishes to GitHub Pages on every push
to `main`. In the repository settings set **Pages → Source** to **GitHub Actions**.
