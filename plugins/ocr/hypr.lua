-- Screen OCR: select a region, extract text with tesseract, copy to clipboard.
-- skuld_plugin_dir is this plugin's directory.
local ocr = skuld_plugin_dir .. "/bin/skuld-ocr"
hl.bind("SUPER + SHIFT + O", hl.dsp.exec_cmd(ocr), { desc = "OCR region to clipboard" })
