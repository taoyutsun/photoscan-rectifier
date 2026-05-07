# PhotoScan Rectifier

PhotoScan Rectifier is a portable Windows desktop tool for batch correcting photos taken with a phone before they have been cropped or straightened. It detects the page, document, projection screen, or display area inside each photo, applies perspective correction, performs basic image enhancement, and exports the results as images or a combined PDF.

It is useful for seminar slide photos, classroom projection photos, paper documents, contracts, forms, receipts, whiteboards, blackboards, announcements, posters, book pages, handouts, and screen photos.

[繁體中文 README](README.md)

## Features

- Fully local processing. Photos are not uploaded.
- No API key, paid API, or cloud dependency.
- Import multiple images or drag in a whole folder.
- Supports JPG, JPEG, PNG, and WEBP.
- Applies EXIF orientation correction.
- Sort by file name or EXIF capture time.
- Batch automatic page / document boundary detection.
- Perspective correction and rectangular output.
- Manual correction with four corner handles and four edge handles.
- Batch enhancement presets and basic brightness / contrast controls.
- Export corrected images as JPG or PNG.
- Export all corrected pages into a single PDF.
- Save and reopen `.psrproj` project files.

## Privacy

All image processing runs locally on your Windows machine. PhotoScan Rectifier does not upload photos, does not use cloud APIs, and does not require any API key.

The app does not write to the Windows registry. In development mode, dependencies are installed into a project-local `.venv`.

## Download And Run

### Portable exe

If a Windows build is available in GitHub Releases, download `PhotoScan Rectifier.exe` and run it directly. No installer is required.

### Run From Source

Requirements:

- Windows 10 / Windows 11
- Python 3.10+

Run:

```powershell
.\run_dev.bat
```

The script creates a local virtual environment, installs dependencies, and starts the GUI.

Manual setup:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

## Basic Workflow

1. Open PhotoScan Rectifier.
2. Drag in image files or a whole folder, or use Add Images / Add Folder.
3. Choose a preset such as Slides / Projection, Paper Document, Whiteboard / Blackboard, or Poster / Announcement.
4. Click Batch Auto Detect.
5. Review thumbnail status on the left:
   - Green: automatic detection succeeded
   - Yellow: review recommended
   - Red: manual correction needed
   - Gray: not detected yet
6. Open pages that need review.
7. In Original Photo mode, drag yellow handles to adjust corners or cyan handles to move an entire edge.
8. Switch to Corrected Photo mode to verify the result.
9. Apply the same crop or image settings to selected pages, following pages, or all pages when useful.
10. Choose export format, page ratio, and output width.
11. Export corrected images and/or a PDF.

## Export

Supported outputs:

- Corrected images: JPG / PNG
- Single PDF: one corrected image per page
- Images and PDF at the same time

Default output names:

- Images: `page_001.jpg`, `page_002.jpg`
- PDF: `photoscan_rectifier_output.pdf`

When the Slides / Projection preset is selected, the image prefix can be changed to `slide`.

## Project Files

Projects can be saved as `.psrproj` files so you can continue later.

The project file stores:

- Original image paths
- Page order
- Corner coordinates for each image
- Detection confidence and status
- Preset
- Enhancement settings
- Export settings

The project file does not copy source photos. If photos are moved or deleted, the app will warn you when reopening the project.

## Keyboard Shortcuts

| Shortcut | Action |
| --- | --- |
| `A` | Auto-detect current page |
| `B` | Batch auto-detect all pages |
| `Left` / `Right` | Previous / next image |
| `Ctrl+S` | Save project |
| `Ctrl+O` | Open project |
| `Ctrl+E` | Export |
| `Delete` | Delete current page |
| `R` | Re-detect current page |
| `Space` | Toggle original / corrected preview |
| `Ctrl++` | Zoom in |
| `Ctrl+-` | Zoom out |
| `Ctrl+0` | Fit to window |

## Known Limitations

- Automatic detection uses traditional OpenCV image processing, not an AI model. Very dark photos, strong reflections, complex backgrounds, or unclear boundaries may require manual correction.
- Manual correction is performed in Original Photo mode. Switch to Corrected Photo mode to inspect the output.

## Author

PhotoScan Rectifier is designed and maintained by Arthur Tao.

- Blog: https://taoyutsun.blogspot.com/
- Facebook: https://facebook.com/arthurtaoyutsun
- Source code: https://github.com/taoyutsun/photoscan-rectifier

## License

MIT License
