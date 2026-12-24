# eNIT

## Google Drive file storage

The site can list and serve PDFs from the public Google Drive folder configured
for this project. The folder should contain the contents of the existing
`home/static/storage` directory, preserving its subfolders and filenames.

1. Enable the Google Drive API in the Google Cloud project associated with your
   API key.
2. Share the storage folder so anyone with the link can view its files.
3. For local development, the app reads the key from the ignored
   `DRIVE_API.txt` file if `GOOGLE_DRIVE_API_KEY` is not set.
4. On the hosting platform, set `GOOGLE_DRIVE_API_KEY` as a secret. Do not
   upload or commit `DRIVE_API.txt`.
5. The folder ID already defaults to this project's configured public folder.
   To use a different folder, set `GOOGLE_DRIVE_STORAGE_FOLDER_ID`.

When both settings are available, the app reads the Drive folder index and
streams requested PDFs through the Django site. Without the API key, it
continues using the files in `home/static/storage`, which keeps local
development working.

Google Drive is not a CDN: file requests use your web host's bandwidth, and
Drive API and download quotas still apply. For high traffic, use object storage
with a CDN instead.
