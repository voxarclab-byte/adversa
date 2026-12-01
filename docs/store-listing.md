# Adversa store listing

Do not put reviewer passwords, signing keys, or API keys in this file. Provide them in the store consoles at submission time.

## Identity

- Name: Adversa
- Subtitle: Authorized AI red teaming
- Bundle / application id: `com.ramprakash.adversa`
- Developer: Ramprakash Kalyanaraman
- Category: Business (Google Play) and Business (App Store)
- Age rating: 17+ / not for children. The app is a professional security tool.

## Description

Adversa helps a team test AI systems they own or are authorized to test. It runs signed probes against a registered demo or an approved target, records the transcript, and asks a person to confirm any finding.

Adversa is not a tool for breaking into systems you do not control. The hosted app refuses targets outside its allowlist. You must confirm you are allowed to test a system before you register it.

## Keywords

AI red team, authorized testing, security assessment, LLM evaluation, findings review

## Short description

Test AI systems you own or are authorized to test. Not a hacking tool.

## Live app

The hosted console is [https://adversa-eight.vercel.app](https://adversa-eight.vercel.app). The Android and iOS wrappers load that URL.

## Privacy and terms

Privacy policy: [https://adversa-eight.vercel.app/privacy](https://adversa-eight.vercel.app/privacy)

Terms: [https://adversa-eight.vercel.app/terms](https://adversa-eight.vercel.app/terms)

Use the privacy URL as the store privacy-policy link. The page covers account email, hashed passwords, encrypted evidence, on-device biometric unlock, optional finding alerts with no message body, and the system share sheet.

## Data safety and privacy label

| Data | Collected | Shared | Purpose |
| --- | --- | --- | --- |
| Email address | yes | no | Account |
| Password | hashed only | no | Account |
| Test evidence | yes, encrypted | no | The assessment the user ran |
| Product interaction | coarse, audit log | no | Security of the service |

No advertising, no sale of data, no tracking across other companies' apps. Biometrics stay on the device. Push tokens, when enabled, are used only to say a finding is ready.

## Reviewer demo

Create the reviewer account on https://adversa-eight.vercel.app at submission time. Put the values in the store review notes, not in git. Use these placeholders in any draft note:

- Email: `<REVIEWER_EMAIL>`
- Password: `<REVIEWER_PASSWORD>`

The account should already contain the Northwind demo targets and one completed Harbor Desk run so the reviewer can open a finding without registering an external system.

Tell the reviewer: open https://adversa-eight.vercel.app, sign in with `<REVIEWER_EMAIL>` and `<REVIEWER_PASSWORD>`, open Findings, and read a report. Do not ask them to attack a third-party site. The app will reject that.

## Native scope

The iOS and Android apps wrap https://adversa-eight.vercel.app and add an offline screen, pull to refresh, biometric unlock, a share sheet for reports, and a stub for finding alerts. `codemagic.yaml` builds the iOS archive and the Android release AAB. The Android keystore is the Codemagic code-signing identity `adversa_keystore` in the `adversa_android` group. It is not in the repo.
