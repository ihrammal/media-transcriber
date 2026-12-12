# Release checks for 1.4.0

Run the complete tests in `tests/`, build the application, verify packaged sources and run the packaged offline self-test. Compile the isolated QA installer and verify fresh installation, upgrade, shortcut choices and uninstall before compiling the public installer.

Verify English and Arabic Settings navigation: arrows select tabs; Tab and Shift+Tab reach controls; Space changes checkboxes. The automatic-check label must explicitly mention updates. Scroll containers must not take keyboard focus. Confirm the renamed application remains discoverable through the existing GitHub updater and retains the previous installation identity and profile.

Pro edition: confirm that a free profile is offered the trial from every Pro menu item; that the trial starts once and shows its days left in the window title; that a key made with the private key generator activates (paste and file), shows the licensee in About (F12) and can be removed; and that a truncated key is refused with a clear message. Never publish the key generator folder or private_key.json; confirm `git status` shows neither. If PURCHASE_URL in vt_license.py is set, confirm Buy Pro opens it.

Keep private recordings, transcripts, reader logs, test profiles, comparison dependencies and QA installers out of release assets. Publish only the public installer, checksum and release notes. Retain source and useful validation evidence locally until publication is verified.

Reader observations and their limits are recorded in SCREEN_READER_TESTING.md. Automated accessibility checks do not establish spoken-output compatibility with every reader.

## 27 November 2026 release review

- All 188 automated tests passed. The frozen executable matched all 16 checked source modules and passed the offline self-test, including subtitle rendering.
- The isolated 1.4.0 QA installer passed fresh installation, component changes on reinstall, shortcut selection, the API-only configuration, and uninstall. See `test-results/installer-report.json` for the local record.
- Building an installer now stages the new output before replacing a candidate with the same version. A failed build or a version mismatch preserves the existing installer, as does building a later version.
