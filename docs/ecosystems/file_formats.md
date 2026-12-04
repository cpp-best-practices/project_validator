# File formats

Learn more: [PNG](https://www.w3.org/TR/png-3/), [JPEG](https://jpeg.org/jpeg/),
[GIF](https://www.w3.org/Graphics/GIF/spec-gif89a.txt), [BMP](https://en.wikipedia.org/wiki/BMP_file_format),
[ICO](https://en.wikipedia.org/wiki/ICO_(file_format)), [WebP](https://developers.google.com/speed/webp),
[SVG](https://www.w3.org/Graphics/SVG/), [ZIP archive](https://en.wikipedia.org/wiki/ZIP_(file_format)), [tar
archive](https://www.gnu.org/software/tar/manual/html_node/Standard.html), [gzip](https://www.gzip.org/),
[bzip2](https://sourceware.org/bzip2/), [xz](https://tukaani.org/xz/), [SQLite
database](https://www.sqlite.org/fileformat.html), [PDF](https://en.wikipedia.org/wiki/PDF),
[WAV](https://en.wikipedia.org/wiki/WAV), [INI](https://en.wikipedia.org/wiki/INI_file),
[CSV](https://www.rfc-editor.org/rfc/rfc4180),
[TSV](https://www.iana.org/assignments/media-types/text/tab-separated-values),
[PEM](https://www.rfc-editor.org/rfc/rfc7468), [Property list](https://en.wikipedia.org/wiki/Property_list).

Committed files that are not programs: images (`.png`, `.jpg`, `.jpeg`, `.gif`, `.bmp`, `.ico`, `.webp`, `.svg`),
archives (ZIP `.zip` and formats built on it: `.jar`, `.war`, `.ear`, `.aar`, `.whl`, `.nupkg`, `.vsix`, `.epub`,
`.docx`, `.xlsx`, `.pptx`, `.odt`, `.ods`, `.odp`; tar `.tar` `.tgz`; `.gz`, `.bz2`, `.xz`, `.tar.gz`, `.tar.bz2`,
`.tar.xz`), SQLite databases (`.sqlite`, `.sqlite3`, `.db3`), PDF (`.pdf`), WAV (`.wav`), INI (`.ini`, `setup.cfg`,
`.editorconfig`, `.gitmodules`), CSV (`.csv`), TSV (`.tsv`), PEM (`.pem`) and property lists (`.plist`, XML or
binary). Like [Data](data.md), these are formats: no code check applies, they make no language the project's, and
images and archives do not weigh in a language's share of the code.

## `data-wellformed`

The validator reads each file with Python's standard library (upstream #383, part A) and fails one that is unsound:

- **Images:** the format's signature; PNG chunk checksums, IHDR first, IEND last, image data decompresses; JPEG marker
  segments and end of image; GIF blocks up to the trailer; BMP, ICO and WebP declared sizes fit the file; SVG parses
  as XML (external entities never read).
- **Archives:** every ZIP member decompresses with a correct checksum; tar members fit; gzip, bzip2 and xz streams
  decompress to the end. A member written outside the archive (`../`, an absolute path, a link pointing out) fails.
- **Databases and documents:** SQLite passes `PRAGMA integrity_check` (in memory); PDF has its `%PDF-` header and
  `startxref` and `%%EOF` trailer; WAV RIFF chunks fit and include `fmt` and `data`.
- **Text formats:** INI has section headers (except an `.editorconfig` preamble); each CSV or TSV record has as many
  fields as the header; each PEM block has its END and a base64 body; a property list loads.

A file that is something else is named as such: **a Git LFS pointer committed in place of the file** (run
`git lfs pull`, or check `.gitattributes`), an HTML error page saved as an archive, a JPEG named `.png`, or a PNG
whose line endings a `.gitattributes` text setting changed.

Decompression stops at 64 MiB; what was read is taken as sound. Files over 5 MiB are not read (`large-files` asks for
Git LFS). Test files (`tests/`, fixtures, a fuzz corpus) are only reported.

`file-soundness` is the other side: whether CI runs a tool (ClamAV, magick, qpdf, ...) over these files.
