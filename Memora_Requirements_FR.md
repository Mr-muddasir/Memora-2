# Memora — Functional Requirements (from the final SRDS, Section 3.1)

Source: SRDS dated 29 Nov 2026, Tables 3.1–3.11. **179 requirements.** Each requirement is "The system shall …" and must have code and at least one test.
Use-case column = the use cases (UC-nn) that cover the requirement. "All" = applies to all use cases.

**About `[TBD]` in the texts below:** the SRDS left some values open. Every one is fixed in `Memora_PRD.md` §2 (Final decisions). When a requirement says `[TBD]`, use the PRD §2 value. Requirements marked "[TBD]" at the end (FR-M1-16, FR-M3-24, FR-M9-17, FR-M9-18) are resolved in PRD §2 as: FR-M1-16 included; FR-M3-24 excluded in v1.0; FR-M9-17 included (daily, weekly); FR-M9-18 excluded in v1.0.


## M1 — Authentication, Profiles and Role-Based Access

| ID | Requirement | Use cases |
|---|---|---|
| FR-M1-01 | The system shall allow a new user to register with a name, an email address, a password and one role: Doctor, Patient or Caretaker. | UC-01 |
| FR-M1-02 | The system shall send a verification email to the address given at registration. | UC-01 |
| FR-M1-03 | The system shall allow the user to request a new verification email from the Verify Email screen. | UC-01 |
| FR-M1-04 | The system shall reject a registration when the email address is already registered, and shall show an error message. | UC-01 |
| FR-M1-05 | The system shall reject a password shorter than [TBD] characters at registration and at password reset. | UC-01, UC-04 |
| FR-M1-06 | The system shall not allow login until the email address is verified. | UC-02 |
| FR-M1-07 | The system shall allow a verified user to log in with the registered email address and password. | UC-02 |
| FR-M1-08 | The system shall reject a login with wrong credentials and shall show one message that does not say whether the email address or the password was wrong. | UC-02 |
| FR-M1-09 | The system shall keep the user logged in on the phone until the user logs out or the session token expires. Session duration: [TBD]. | UC-02 |
| FR-M1-10 | The system shall not allow a user to change the role after registration. | UC-01, UC-05 |
| FR-M1-11 | The system shall show the home screen of the role after login: the Patient Dashboard for a Patient, Doctor Home for a Doctor and Caretaker Home for a Caretaker. | UC-02 |
| FR-M1-12 | The system shall allow a logged-in user to log out, and shall delete the session token from the phone at logout. | UC-03 |
| FR-M1-13 | The system shall allow a user to request a password reset by entering the registered email address, and shall show the same confirmation message whether or not the address is registered. | UC-04 |
| FR-M1-14 | The system shall allow the user to set a new password through the link in the reset email. | UC-04 |
| FR-M1-15 | The system shall show the name, the email address and the role of the logged-in user on the Profile screen, and shall allow the user to change the name. | UC-05 |
| FR-M1-16 | The system shall allow the user to change the email address. [TBD] | UC-05 |
| FR-M1-17 | The system shall show a privacy notice before account creation. The notice shall state that photos, voice recordings and text are processed on a server by AI components, that doctors and caretakers can see data of a patient only after the patient accepts a link, and that questions about consultation records are processed by an external language service. | UC-01 |
| FR-M1-18 | The system shall allow each function only to the roles that Table 2.2 permits, and shall reject a request from any other role with an error message. | All |
| FR-M1-19 | The system shall delete the user account and all data of the user after the user confirms the deletion (see FR-BE-11). Transcripts and care notes that a Doctor saved for a patient belong to the patient and shall stay with the patient. | UC-06 |
| FR-M1-20 | The system shall end all care links of a user whose account is deleted. | UC-06 |

## M2 — Patient Management and Care Relationships

| ID | Requirement | Use cases |
|---|---|---|
| FR-M2-01 | The system shall allow a Doctor or a Caretaker to send a care link request by entering the registered email address of a patient. | UC-07 |
| FR-M2-02 | The system shall show the same confirmation message ("If this email address belongs to a Patient account, the request was sent") whether or not the email address belongs to a Patient account. | UC-07 |
| FR-M2-03 | The system shall reject a request when a pending or active link already exists between the two accounts, and shall show an error message. | UC-07 |
| FR-M2-04 | The system shall show a Patient the pending requests with the name and role of each sender and the data that the sender will be able to see. | UC-08 |
| FR-M2-05 | The system shall allow a Patient to accept or decline a pending request. Accepting shall make the link Active. Declining shall make the link Declined. | UC-08 |
| FR-M2-06 | The system shall allow a Patient to end any link of the Patient at any time after confirmation. | UC-09 |
| FR-M2-07 | The system shall allow a Doctor or a Caretaker to end an own link, or to cancel an own pending request, after confirmation. | UC-09 |
| FR-M2-08 | The system shall reject every request of a Doctor or a Caretaker for data of a patient from the moment the link is not Active, starting with the next request. | UC-09, UC-22, UC-25, UC-26 |
| FR-M2-09 | The system shall list the links of the user: a Patient sees linked doctors and caretakers, a Doctor and a Caretaker see linked patients. Each entry shall show the name, the role, the status and the start date. | UC-09 |
| FR-M2-10 | The system shall allow a Patient to have several linked doctors and caretakers, and a Doctor or a Caretaker to have several linked patients. | UC-07, UC-08 |
| FR-M2-11 | The system shall allow a Doctor or a Caretaker to open data of a patient only while an Active link exists. | UC-22, UC-23, UC-25, UC-26 |
| FR-M2-12 | The system shall keep the records that a Doctor saved for a patient in the records of the patient when the link ends. | UC-09 |

## M3 — Memory Capture and Storage

| ID | Requirement | Use cases |
|---|---|---|
| FR-M3-01 | The system shall allow a Patient to create a text note and shall store it with the date and time of creation. | UC-10 |
| FR-M3-02 | The system shall reject a text note, transcript or care note that is empty or contains only spaces, and shall show an error message. | UC-10, UC-13, UC-14 |
| FR-M3-03 | The system shall allow a Patient to record a voice note inside the application using the phone microphone, and shall allow the Patient to stop, play back, discard and save the recording. | UC-11 |
| FR-M3-04 | The system shall ask for microphone permission before the first recording. If the user denies it, the system shall show a message that explains how to allow it and shall not start recording. | UC-11 |
| FR-M3-05 | The system shall stop a recording that reaches the maximum duration of [TBD] and shall allow the Patient to save it. | UC-11 |
| FR-M3-06 | The system shall keep the original audio of every saved voice note and shall allow the Patient to play it back. | UC-11, UC-24 |
| FR-M3-07 | The system shall allow a Patient to add a photograph by taking it with the phone camera or by choosing it from the phone storage. | UC-12 |
| FR-M3-08 | The system shall reject a photograph that is larger than [TBD] or is in an unsupported format, and shall show an error message. | UC-12 |
| FR-M3-09 | The system shall allow the Patient to enter an optional place label for a photograph, by text or by voice, before saving the photograph. | UC-12 |
| FR-M3-10 | The system shall allow a Patient to save a consultation transcript by pasting text into the application. | UC-13 |
| FR-M3-11 | The system shall allow a Patient or a Doctor to save a consultation transcript by choosing a .txt file from the phone storage. | UC-13 |
| FR-M3-12 | The system shall reject a transcript that is longer than [TBD] or comes from a file that is not a .txt file, and shall show an error message. | UC-13 |
| FR-M3-13 | The system shall allow a Doctor to save a consultation transcript only for a patient with an Active link, chosen from the list of linked patients. | UC-13 |
| FR-M3-14 | The system shall allow a Doctor to write a care note (consultation instructions or care-related notes as text) for a patient with an Active link. | UC-14 |
| FR-M3-15 | The system shall store every memory (text note, voice note, photograph, consultation transcript, care note) with a unique identifier, the patient who owns it, the account that created it (author), the role of the author, the type and the creation date and time. | UC-10, UC-11, UC-12, UC-13, UC-14 |
| FR-M3-16 | The system shall build a searchable description for every memory from its content: the note text, the voice transcript, the detected item names with the place label, the transcript text or the care note text. | UC-10, UC-11, UC-12, UC-13, UC-14 |
| FR-M3-17 | The system shall show the processing status of every memory as Processing, Ready or Failed. | UC-10, UC-11, UC-12, UC-13, UC-14, UC-24 |
| FR-M3-18 | The system shall allow the user to retry the processing of a memory whose status is Failed, without entering the content again. | UC-11, UC-12, UC-13, UC-14 |
| FR-M3-19 | The system shall allow a Patient to edit the text of a text note, and the transcript text of a voice note so that the Patient can correct a wrong transcription. | UC-15 |
| FR-M3-20 | The system shall allow a Doctor to edit the text of a care note that the Doctor wrote. | UC-15 |
| FR-M3-21 | The system shall allow a Patient to delete any memory of the Patient, and shall allow a Doctor to delete only the transcripts and care notes that the Doctor saved. Deleting shall also delete the linked audio, photograph, detected items and search index entries. | UC-15 |
| FR-M3-22 | The system shall ask the user to confirm before it deletes a memory. | UC-15 |
| FR-M3-23 | The system shall show the name and role of the author with every consultation transcript and care note. | UC-17, UC-19, UC-24, UC-25, UC-26 |
| FR-M3-24 | The system shall allow a Patient to upload an existing audio file as a voice note. [TBD] | UC-11 |

## M4 — Speech Recognition and Transcript Processing

| ID | Requirement | Use cases |
|---|---|---|
| FR-M4-01 | The system shall convert the audio of a saved voice note into English text. | UC-11 |
| FR-M4-02 | The system shall convert a spoken search or question into English text. | UC-17, UC-18, UC-19 |
| FR-M4-03 | The system shall convert a spoken place label into English text. | UC-12, UC-16 |
| FR-M4-04 | The system shall store the transcript with its voice note and shall show it next to the audio player. | UC-11 |
| FR-M4-05 | The system shall set the status of a voice note to Failed, keep its audio and show a message with a Retry button when no speech is recognized or the conversion fails. | UC-11 |
| FR-M4-06 | The system shall show the recognized text of a spoken query or place label to the user and shall allow the user to edit it before it is used. | UC-12, UC-16, UC-17, UC-18, UC-19 |
| FR-M4-07 | The system shall show the notice "English only" on every screen that records voice. | UC-11, UC-12, UC-16, UC-17, UC-18, UC-19 |
| FR-M4-08 | The system shall prepare a consultation transcript or care note for retrieval by removing repeated blank lines and spaces and dividing the text into passages that keep their order. | UC-13, UC-14 |
| FR-M4-09 | The system shall store the position of each passage in its record, so that a result can show and open the matching passage. | UC-17, UC-19 |

## M5 — AI-Powered Semantic Search and Transcript Understanding

| ID | Requirement | Use cases |
|---|---|---|
| FR-M5-01 | The system shall create or update the semantic search index entries of a memory when the memory is created or its searchable description changes. | UC-10, UC-11, UC-12, UC-13, UC-14, UC-15, UC-16 |
| FR-M5-02 | The system shall remove the index entries of a memory when the memory is deleted. | UC-06, UC-15 |
| FR-M5-03 | The system shall accept a typed English query or question. | UC-17, UC-18, UC-19 |
| FR-M5-04 | The system shall accept a spoken English query or question and shall convert it to text through M4. | UC-17, UC-18, UC-19 |
| FR-M5-05 | The system shall return the memories of the logged-in Patient ranked by the similarity between their meaning and the meaning of the query. The system shall not search the data of other users. | UC-17 |
| FR-M5-06 | The system shall show for each search result the memory type, the date and time, and the matching passage or the photograph. For a consultation transcript or a care note the result shall also show the author. | UC-17 |
| FR-M5-07 | The system shall return at most [TBD] results for one query. | UC-17 |
| FR-M5-08 | The system shall show the message "No matching memories found" when no memory reaches the minimum relevance of [TBD]. | UC-17 |
| FR-M5-09 | The system shall recognize a question that asks where an item is (for example "Where are my keys?") as an item-location question. | UC-18 |
| FR-M5-10 | The system shall answer an item-location question with the most recent stored sighting of the item: the photograph, the item name, the place label and the time. | UC-18 |
| FR-M5-11 | The system shall list the earlier sightings of the same item below the answer, newest first. | UC-18 |
| FR-M5-12 | The system shall show the message "No photo of this item has been saved" when no stored item matches the question, and shall then show the normal search results for the same text. | UC-18 |
| FR-M5-13 | The system shall show the statement "Last seen in a photo taken on [date and time]. The item may have moved." with every item answer. | UC-18 |
| FR-M5-14 | The system shall retrieve, for a question about consultation records, the most relevant passages from the consultation transcripts and care notes of the Patient. | UC-19 |
| FR-M5-15 | The system shall create the answer to such a question in simple language through the Language Model Component, using only the retrieved passages. | UC-19 |
| FR-M5-16 | The system shall send to the Language Model Component only the question and the retrieved passages. It shall not send other records, the name or the email address of the user. | UC-19 |
| FR-M5-17 | The system shall show with every answer the source passages with their date and author, and a control that opens the full record. | UC-19 |
| FR-M5-18 | The system shall show the message "The saved consultation records do not contain an answer to this question." and shall not create an answer when no relevant passage is found. | UC-19 |
| FR-M5-19 | The system shall allow a Patient to request a summary of one consultation transcript or care note in simple language, and shall show the summary with a link to the full record. | UC-19 |
| FR-M5-20 | The system shall show the notice "This answer was created by an AI component. Please check the source text." and the medical disclaimer with every answer and summary. | UC-19 |
| FR-M5-21 | The system shall show, before the first answer or summary, a notice that the question and the matching text are sent to an external language service, and shall continue only after the Patient accepts. | UC-19 |
| FR-M5-22 | The system shall show the matching passages without a generated answer when the Language Model Component is not available. | UC-19 |

## M6 — Computer Vision and Object Detection

| ID | Requirement | Use cases |
|---|---|---|
| FR-M6-01 | The system shall detect recognizable items in every saved photograph and shall return an item name and a confidence value for each detected item. | UC-12 |
| FR-M6-02 | The system shall store each detected item linked to its photograph. | UC-12 |
| FR-M6-03 | The system shall show the detected items to the Patient after a photograph is processed, so that the Patient can check them. | UC-12 |
| FR-M6-04 | The system shall keep the photograph and show the message "No items detected" when no item is detected, and shall allow the Patient to add items by hand. | UC-12, UC-16 |
| FR-M6-05 | The system shall allow the Patient to add an item name to a photograph by hand. | UC-16 |
| FR-M6-06 | The system shall allow the Patient to change the name of a stored item. | UC-16 |
| FR-M6-07 | The system shall allow the Patient to delete a stored item that is wrong. | UC-16 |
| FR-M6-08 | The system shall allow the Patient to add or edit the place label of a photograph at any time, by text or by voice. | UC-16 |
| FR-M6-09 | The system shall mark each item as "detected" or "entered by user". | UC-12, UC-16 |
| FR-M6-10 | The system shall show the notice "Detected items may be incomplete or wrong. Please check the photo." on the photograph result screen. | UC-12 |
| FR-M6-11 | The system shall use the date and time stored in the photograph file as the sighting time. If the file has none, the system shall use the date and time at which the photograph was saved. | UC-12, UC-18 |
| FR-M6-12 | The system shall allow the user to retrieve photographs by the name of a detected item. | UC-17, UC-24, UC-25 |
| FR-M6-13 | The system shall show "No place entered" when a photograph has no place label. The system shall not claim to identify the place of an item itself. | UC-18, UC-25 |

## M7 — Patient Health Readings

| ID | Requirement | Use cases |
|---|---|---|
| FR-M7-01 | The system shall allow a Patient to record a blood pressure reading with a systolic value and a diastolic value in mmHg, a date and time, and an optional note. | UC-20 |
| FR-M7-02 | The system shall allow a Patient to record a blood sugar reading with a value in mg/dL, a date and time, and an optional note. | UC-20 |
| FR-M7-03 | The system shall set the date and time of a new reading to the current time, shall allow the Patient to change it to an earlier time, and shall reject a time in the future. | UC-20, UC-21 |
| FR-M7-04 | The system shall reject a reading that has a missing value, a value that is not a number or a value outside the accepted range of [TBD], and shall show an error message. | UC-20, UC-21 |
| FR-M7-05 | The system shall allow a Patient to edit a reading of the Patient. | UC-21 |
| FR-M7-06 | The system shall allow a Patient to delete a reading of the Patient after confirmation. | UC-21 |
| FR-M7-07 | The system shall list the readings of a patient from newest to oldest, with type, values, unit, date, time and note. | UC-22 |
| FR-M7-08 | The system shall allow the user to filter the readings by type (blood pressure, blood sugar) and by a date range. | UC-22 |
| FR-M7-09 | The system shall allow a Doctor and a Caretaker with an Active link to view the readings of the patient, and shall not allow them to add, edit or delete readings. | UC-22 |
| FR-M7-10 | The system shall not label a reading as normal, high or low, and shall not give advice about a reading. The system shall show the notice "Memora stores readings for reference. It does not interpret them." on the screens that show readings. | UC-20, UC-22 |

## M8 — Caretaker Dashboard and Care Coordination

| ID | Requirement | Use cases |
|---|---|---|
| FR-M8-01 | The system shall show a Caretaker the list of linked patients on Caretaker Home, with a message when there is none. | UC-26 |
| FR-M8-02 | The system shall show on the Patient Care Summary screen the latest blood pressure reading and the latest blood sugar reading of the patient, each with its date and time. | UC-26 |
| FR-M8-03 | The system shall show on the Patient Care Summary screen the consultation transcripts and care notes of the patient, each with date, author and a short preview, and shall allow the Caretaker to open the full text. | UC-26 |
| FR-M8-04 | The system shall show on the Patient Care Summary screen the reminders and follow-ups of the patient in two groups, Upcoming and Completed. | UC-26 |
| FR-M8-05 | The system shall allow the Caretaker to open the reading history and the report of the patient from the Patient Care Summary screen. | UC-22, UC-23, UC-26 |
| FR-M8-06 | The system shall allow the Caretaker to create, edit, complete and delete reminders and follow-ups of the patient from the Patient Care Summary screen. | UC-26, UC-27, UC-28 |
| FR-M8-07 | The system shall not show a Caretaker the text notes, voice notes or photographs of the patient, and shall not allow a Caretaker to search the data of the patient. | UC-26 |

## M9 — Reminders and Follow-Up Tasks

| ID | Requirement | Use cases |
|---|---|---|
| FR-M9-01 | The system shall allow a reminder to be created with a title, a category (Appointment, Daily task or Follow-up), a date, a time and an optional note. | UC-27 |
| FR-M9-02 | The system shall allow a Patient to create reminders for the Patient, and a Caretaker with an Active link to create reminders for the patient. | UC-27 |
| FR-M9-03 | The system shall reject a reminder with an empty title or with a date and time that is not in the future, and shall show an error message. | UC-27, UC-28 |
| FR-M9-04 | The system shall save every reminder to the backend with the account that created it, so that it can be retrieved after login on another phone. | UC-27 |
| FR-M9-05 | The system shall schedule a local notification on the phone of the patient for every upcoming reminder. | UC-27, UC-28, UC-29 |
| FR-M9-06 | The system shall send a message to the phone of the patient when a Caretaker creates, changes or deletes a reminder, so that the application schedules or cancels the local notification. If the phone is not reachable, the application shall apply the change at the next start or login. | UC-27, UC-28, UC-29 |
| FR-M9-07 | The system shall show the scheduled notification at the reminder time when the application is closed and when the phone has no internet connection. | UC-29 |
| FR-M9-08 | The system shall show the reminder title in the notification, and shall open the reminder details when the user taps the notification. | UC-29 |
| FR-M9-09 | The system shall allow a Patient, and a Caretaker with an Active link, to edit a reminder, and shall cancel the old notification and schedule a new one. | UC-28 |
| FR-M9-10 | The system shall allow a Patient, and a Caretaker with an Active link, to mark a reminder as completed, and shall cancel its pending notification. | UC-28 |
| FR-M9-11 | The system shall allow a Patient, and a Caretaker with an Active link, to delete a reminder after confirmation, and shall cancel its pending notification. | UC-28 |
| FR-M9-12 | The system shall list the reminders in two groups, Upcoming and Completed, with the category and the name of the creator. | UC-26, UC-28 |
| FR-M9-13 | The system shall retrieve the reminders of a Patient at login and shall schedule a local notification for every upcoming reminder. | UC-02 |
| FR-M9-14 | The system shall keep a local copy of the upcoming reminders on the phone, and shall reschedule their notifications after the phone restarts. | UC-29 |
| FR-M9-15 | The system shall ask for notification permission when the first reminder is created or received on the phone. If the Patient denies it, the system shall show a message that alerts will not be shown. | UC-27, UC-29 |
| FR-M9-16 | The system shall cancel all scheduled notifications on the phone when the user logs out or deletes the account. | UC-03, UC-06 |
| FR-M9-17 | The system shall allow a reminder to repeat daily or weekly. [TBD] | UC-27 |
| FR-M9-18 | The system shall allow a Patient to create and edit reminders without an internet connection and shall synchronize them when the connection returns. [TBD] | UC-27, UC-28 |

## M10 — Dashboard, Reports and Memory Retrieval

| ID | Requirement | Use cases |
|---|---|---|
| FR-M10-01 | The system shall show the Patient Dashboard after login of a Patient, with the memories of the Patient listed from newest to oldest. | UC-24 |
| FR-M10-02 | The system shall show for each listed memory its type, its date and time, a short preview and its status, and for a consultation transcript or care note also the author. | UC-24 |
| FR-M10-03 | The system shall allow the Patient to filter the list by memory type: text note, voice note, photograph, consultation transcript or care note. | UC-24 |
| FR-M10-04 | The system shall allow the Patient to filter the list by a date or a date range. | UC-24 |
| FR-M10-05 | The system shall allow the Patient to filter the list by the name of a detected item. | UC-24 |
| FR-M10-06 | The system shall show only the memories that match all selected filters. | UC-24 |
| FR-M10-07 | The system shall allow the Patient to clear all filters with one action. | UC-24 |
| FR-M10-08 | The system shall show the full content of a memory on the Memory Detail screen, together with its source: the audio and transcript of a voice note, the photograph with its detected items, place label and time, or the full text of a transcript or care note with its author. | UC-24 |
| FR-M10-09 | The system shall offer Edit and Delete actions on the Memory Detail screen to the users who may use them (FR-M3-19 to FR-M3-21). | UC-15 |
| FR-M10-10 | The system shall show the search results on a separate screen, and shall open the source of a result (the photograph or the matching passage) when the user selects it. | UC-17 |
| FR-M10-11 | The system shall show an explanatory message when a list or a search has no entries. | UC-17, UC-22, UC-24, UC-25 |
| FR-M10-12 | The system shall load lists of memories and readings in pages of [TBD] entries. | UC-22, UC-24 |
| FR-M10-13 | The system shall show on the Patient Dashboard the search box, the controls for adding a memory, the latest blood pressure and blood sugar readings, the next upcoming reminders, the number of pending link requests, and the navigation to Health Readings, Reminders, Care Links and Profile. | UC-17, UC-18, UC-24 |
| FR-M10-14 | The system shall show the answer to an item-location question on the Item Answer screen, with the photograph, item name, place label and time. | UC-18 |
| FR-M10-15 | The system shall show the answer to a question about consultation records on the Consultation Answer screen, with the answer, the source passages and the notices. | UC-19 |
| FR-M10-16 | The system shall show a Doctor the list of linked patients on Doctor Home, with a message when there is none. | UC-25 |
| FR-M10-17 | The system shall show a Doctor for a linked patient four sections: Text notes, Photographs, Health readings and Consultation records. | UC-25 |
| FR-M10-18 | The system shall show in the section Consultation records of a Doctor only the transcripts and care notes that this Doctor saved for the patient. | UC-25 |
| FR-M10-19 | The system shall show a Doctor a photograph of the patient with its detected items, place label and time, and shall not show voice notes of the patient to a Doctor. | UC-25 |
| FR-M10-20 | The system shall allow a Patient, and a Doctor or a Caretaker with an Active link, to create a PDF report of the blood pressure and blood sugar readings of the patient for a chosen date range. | UC-23 |
| FR-M10-21 | The system shall put in the PDF report the name of the patient, the date range, the date of creation, a table of the readings (date, time, type, values, unit, note) and the notice "Memora stores readings for reference. It does not interpret them." | UC-23 |
| FR-M10-22 | The system shall allow the user to save the PDF report on the phone and to share it with the Android sharing function. | UC-23 |
| FR-M10-23 | The system shall show the message "No readings in this date range" and shall not create a report when the chosen range has no readings. | UC-23 |

## BE — Backend and Database Services

| ID | Requirement | Use cases |
|---|---|---|
| FR-BE-01 | The system shall provide REST APIs over HTTPS for all functions of the mobile application. | All |
| FR-BE-02 | The system shall require a valid session token on every API request, except registration, login, password reset and verification email requests. | All |
| FR-BE-03 | The system shall check on every request the role of the user and, for data of another user, the Active link that gives access (see Table 2.2), and shall reject a request that fails the check. | All |
| FR-BE-04 | The system shall store user accounts, authentication data and roles in Supabase. | UC-01, UC-02, UC-04 |
| FR-BE-05 | The system shall store profiles, care links, health readings and reminders in Supabase, and memory documents, detected items and text passages in MongoDB. | All |
| FR-BE-06 | The system shall store the photograph and audio files of memories in a file storage that is selected during implementation. Storage choice: [TBD]. | UC-11, UC-12 |
| FR-BE-07 | The system shall call the speech recognition, semantic search, language model and object detection components only through defined interfaces. | UC-11, UC-12, UC-16, UC-17, UC-18, UC-19 |
| FR-BE-08 | The system shall run voice transcription, indexing and item detection as background jobs and shall update the status of the memory when each job ends. | UC-11, UC-12, UC-13, UC-14 |
| FR-BE-09 | The system shall return every API error as a JSON message with an error code and a text message. | All |
| FR-BE-10 | The system shall not write the content of memories, readings, transcripts or questions to application logs. | All |
| FR-BE-11 | The system shall delete all data of a user (profile, links, readings, reminders, memories, detected items, passages, index entries, photograph and audio files) when the user deletes the account. | UC-06 |
| FR-BE-12 | The system shall validate the type, size and format of every request before processing it. | All |
| FR-BE-13 | The system shall store all date and time values in UTC and shall show them in the time zone of the phone. | All |
| FR-BE-14 | The system shall provide APIs to create, list, edit, complete and delete reminders. | UC-27, UC-28 |
| FR-BE-15 | The system shall provide one search API that returns either an item answer or a ranked list of memories. | UC-17, UC-18 |
| FR-BE-16 | The system shall store the numeric representations used by semantic search in a store that is selected during implementation. Store choice: [TBD]. | UC-17, UC-18, UC-19 |
| FR-BE-17 | The system shall send messages to the phone of a patient through a push notification service that is selected during implementation. Service choice: [TBD]. | UC-27, UC-28, UC-29 |
| FR-BE-18 | The system shall create the PDF report of readings on the backend. | UC-23 |
| FR-BE-19 | The system shall provide APIs to create, list, edit and delete health readings. | UC-20, UC-21, UC-22 |
| FR-BE-20 | The system shall provide APIs to send, list, accept, decline, cancel and end care link requests. | UC-07, UC-08, UC-09 |
| FR-BE-21 | The system shall provide an API that answers a question about consultation records or summarizes a record, and that returns the source passages. | UC-19 |

---
Total: 179 requirements.
