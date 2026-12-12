# Screen-reader test record

## 1.4.0 Pro edition: checks to do before publishing

Automated tests confirm that every Pro dialog control has an accessible name in English and Arabic, that Arabic dialogs are right to left, and that find reports the found line. Spoken output still needs a live check with NVDA and JAWS (and Narrator if possible), in English and Arabic:

1. Alt+P opens the Pro menu; every item and its shortcut is read.
2. With a fresh profile, Ctrl+F reads the Pro feature message first, then Tab reaches Start free trial, Enter licence key, Buy Pro and Not now. Enter starts the trial; the confirmation is read; the window title then includes "Pro trial" and the days left.
3. Ctrl+F12: the licence status text is read, Tab reaches the Licence key box, paste a key, Activate; the result message is read. F12 About reads the edition near the top.
4. Find and replace (Ctrl+H) is not modal: F3 and Shift+F3 in the transcript read "Line N: ...". Replace all reads the count; Ctrl+Z in the transcript undoes it.
5. Glossary (Ctrl+Shift+K): both multi-line boxes are named; Tab moves out of them; the saved message is read.
6. Shift all timings (Ctrl+J) and Line length (Ctrl+L): number fields read their labels and values with the arrow keys.
7. Caption style (Ctrl+Shift+O): four combo boxes read label and value.
8. Caption check (Ctrl+Shift+I): the report text area is read line by line; Copy report confirms.
9. Export to more formats (Ctrl+Shift+F): checkboxes read their state; the folder dialog opens; the result lists the files.
10. Escape closes every Pro dialog without changes and focus returns to the main window.


## 26 October: user-reported Settings issue

The user reported unnamed “grouping” stops on Settings pages and an ambiguous startup-check label. Scroll areas and their content no longer take keyboard focus; both have localized page names. Instructions explain Tab/Shift+Tab for controls, Space for checkboxes, and arrows for tab selection. The automatic-check label explicitly mentions updates in both languages. All 159 regression tests passed, including focus traversal from the tab bar into General in English and Arabic and compatibility of the renamed installer with update checking.

Live Windows accessibility inspection exposed the corrected English and Arabic update labels and named General pages. The rebuilt application's eleven checked modules match current source, and its offline transcription/render self-test passed. The isolated 1.3.1 installer passed fresh install, upgrade, shortcuts, API-only installation and uninstall.

After the user explicitly approved a temporary restart, NVDA 2026.2 ran with the separate test profile. Its speech log recorded General tab entry into the interface-language combo box, timestamp checkbox and the corrected update checkbox with its checked state in both languages. All four Settings pages announced their controls: offline engine radio choice, API provider combo and high-contrast checkbox. Right Arrow on the English tab bar announced Speech and translation; Down Arrow in Arabic speech choices announced OpenAI as checked. Ctrl+Tab moved into controls on each page. Named group context is still spoken when entering a page, followed by the actual control; it does not trap keyboard focus. Test-only preference changes were discarded. The usual NVDA profile was restarted afterward.

Raw evidence remains private in test-results/nvda-settings-oct26.log. This records text sent to speech, not a listening or Arabic-pronunciation assessment. Earlier JAWS and Narrator limitations remain; these targeted checks do not certify every workflow or reader.

## Verified in this continuation

All 146 automated tests passed in 28.97 seconds. Existing fixes and settings were preserved. The rebuilt executable also passed its packaged self-test with model downloads disabled, including offline model transcription and video rendering.

NVDA 2026.2 ran with a separate test profile. Its diagnostic log recorded these app-specific speech strings:

- English application title and the source-recording group.
- “Choose audio or video”, button role, and the hint describing the recording selection.
- “Preferences”, dialog role, its explanation, and tab-navigation instructions.
- General, Speech and translation, API keys, and Accessibility tab labels.
- Arabic open-media label «اختيار صوت أو فيديو» and ready-status message.
- Arabic Preferences dialog «التفضيلات», explanation and navigation instructions.
- Arabic Accessibility tab «إمكانية الوصول».

Windows accessibility inspection also exposed the Arabic contrast, focus, simplified layout, progress, sound, hint, welcome and farewell checkboxes. Both greeting labels specify a three-second maximum. Ctrl+, opened Preferences, and Ctrl+Shift+A opened its Accessibility page. Ctrl+Shift+1/2 switched the interface language.

The ignored local evidence is test-results/nvda-oct25.log. It also contains unrelated desktop events, so it must not be distributed as a public test artifact. This document intentionally records only app-related observations.

## Email-reporting addition

All 154 regression tests passed after adding email reporting. The tests check the recipient, encoded English/Arabic draft subjects, the no-email-app fallback, copying the address, the existing GitHub option, and the menu shortcut. Tests mock external launches and clipboard access; no message is sent.

A separate live NVDA 2026.2 check of the new dialog recorded its English and Arabic titles, support-email label and value, and email button. The Arabic copy-address button was also announced. Escape returned focus to the transcript editor, and the clean preview exited with Ctrl+Q. No email action was activated during the live test. Raw evidence remains in the ignored test-results/nvda-report-email.log.

TextBridge already has email reporting to iman.rammal@gmail.com. The published TextBridge.dll was inspected directly: its email-draft method targets that address and preserves Arabic text, and its compiled reporting form contains the address and Email Report button. Its existing form also provides Save and Copy. No changes to TextBridge were needed, and no draft was launched or sent during verification.

The Media Transcriber package check now includes help_menu as an eleventh module. All eleven modules match the updated source, and the rebuilt executable passed its offline self-test.

## Limits and remaining checks

- The log records text sent to the synthesizer; Arabic pronunciation and voice switching need a listening test. The test reader used an English default voice.
- The Windows automation tool reported stale focus and element indexes in the native file picker. Path entry did not verify successfully. This does not establish an application defect, but prevents claiming a complete keyboard/speech workflow.
- JAWS 2026 launched, but no reliable Speech History evidence was captured. JAWS remains unverified. Its documented history shortcut is INSERT+SPACE, then H: https://support.freedomscientific.com/teachers/lessons/5.5.1_SpeechHistory.htm
- Narrator, installed-wizard speech, cancellation, recovery, transcript editing/export and timed-greeting focus restoration still need spoken-output checks.
- Do not treat these results as accessibility conformance certification.

## Packaging check

A comparison of the previous package with current source found that its translation table lacked the newly added English/Arabic shortcut_hint label. The application was rebuilt, and the new verification script confirmed matching code for all ten checked modules, including both translation tables. The release build now runs this comparison before creating an installer so stale application code stops the build.

The refreshed AccessibleMediaTranscriber_Setup_1.4.0.exe compiled successfully. Both version-specific checksum files were updated to match it. The local release summary is test-results/release-screenreader-oct25.json.

## Updated author information and further reader attempts

The updated personal-information document was used only as factual source material. The public author profile includes the updated qualifications, email and five social links; the user's explicit instruction excludes the personal telephone number. The author changes were published to the video-transcriber and textbridge GitHub repositories. Both local applications and installers were rebuilt. Media Transcriber's 154 tests and packaged self-test passed; TextBridge's 20 focused English/Arabic author-panel checks passed.

On 25 October the user confirmed the braille-display test. Record this as user-confirmed, without inferring an unspecified reader version, hardware model, or broader test coverage.

The next JAWS attempt started a background process, but no targetable JAWS window or response to the documented Insert+J and numpad modifier command was obtained. Windows denied closing that test process through the connection. Narrator's computer-use app-access approval timed out. The user was asked to close JAWS manually and approve Narrator access. Neither attempt is counted as a reader pass.
