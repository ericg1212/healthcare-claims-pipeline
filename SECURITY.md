# Security Policy

## Reporting a Vulnerability

To report a security vulnerability, email **eric.grynspan@gmail.com** with:

- Description of the vulnerability
- Steps to reproduce
- Potential impact

Do not open a public GitHub issue for security findings. You will receive a response within 5 business days.

## Notes

This pipeline processes **generated test data only** (Synthea FHIR R4). No real PHI is present in this repository. The pipeline does not de-identify its input; real patient data would need a de-identification step before the load.
