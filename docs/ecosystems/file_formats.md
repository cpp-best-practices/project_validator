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

Committed files that are not programs, judged like [Data](data.md): images (`.png`, `.jpg`, `.jpeg`, `.gif`, `.bmp`,
`.ico`, `.webp`, `.svg`), ZIP archives (`.zip`, `.jar`, `.war`, `.ear`, `.aar`, `.whl`, `.nupkg`, `.vsix`, `.epub`,
`.docx`, `.xlsx`, `.pptx`, `.odt`, `.ods`, `.odp`), tar and compressed files (`.tar`, `.tgz`, `.gz`, `.bz2`, `.xz`),
SQLite databases (`.sqlite`, `.sqlite3`, `.db3`), `.pdf`, `.wav`, INI (`.ini`, `setup.cfg`, `.editorconfig`,
`.gitmodules`), `.csv`, `.tsv`, `.pem` and `.plist`.

## `data-wellformed`

Each file is read with Python's standard library (#383), and an unsound one fails:

- **Images:** the signature; PNG chunk checksums and order, and its data decompresses; JPEG segments to the end of
  image; GIF blocks to the trailer; BMP, ICO and WebP sizes fit the file; SVG parses as XML.
- **Archives:** every ZIP member decompresses with a correct checksum; tar members fit; gzip, bzip2 and xz streams
  decompress to the end. A member written outside the archive (`../`, an absolute path) fails.
- **Databases and documents:** SQLite passes `PRAGMA integrity_check`; PDF has its header and trailer; WAV chunks fit
  and include `fmt` and `data`.
- **Text:** INI has section headers; each CSV or TSV record has as many fields as the header; each PEM block has its END
  and a base64 body; a property list loads.

A file that is something else is named as such: a Git LFS pointer committed in place of the file (run `git lfs pull`, or
check `.gitattributes`), an HTML error page saved as an archive, a JPEG named `.png`, a PNG whose line endings
`.gitattributes` changed.

Decompression stops at 64 MiB, and what was read is taken as sound. `file-soundness` asks whether CI runs a tool over
these files.
