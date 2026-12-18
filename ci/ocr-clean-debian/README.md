# Debian 13 offline OCR acceptance

This branch-only check builds the package from the checked-out source, resolves
dependencies with Debian APT, then runs the installed launcher in an offline,
unprivileged virtual X11 desktop. It exercises missing, corrupted and verified
model files, image-only fallback, human-in-the-loop approval simulated by
XTest, and LibreOffice readback of the editable table. Only the synthetic
grid fixture is used. No release, signing, analytics, or external OCR service.
