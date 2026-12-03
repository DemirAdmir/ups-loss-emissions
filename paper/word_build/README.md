# Rebuild the Word version

```bash
cd paper/word_build
rm -rf build && python -c "import zipfile; zipfile.ZipFile('INFOTEH_template_A4.docx').extractall('build')"
python build_docx.py build ../figures
(cd build && zip -XrDyq ../../UPS_paper_INFOTEH2027.docx .)
```
The paper text is in `build_docx.py` (content section). Figures are taken from `../figures`;
`fig3_regional_co2e_col.png` (single column) is preferred over the page-wide version.
