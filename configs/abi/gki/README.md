# Official Google KMI CRC baselines

Each branch table contains only real ELF symbol CRCs from Google's checked-in
ABI reference at the exact common commit recorded in provenance.json.
STG (6.1+) or libabigail XML (5.10/5.15) is parsed, not a names-only symbol list.
The owner field `google-kmi` denotes this reference, not a discovered module owner.
These are the official KMI reference exports, not all private kernel symbols.

Source URL, source commit, original-reference SHA256, derived table SHA256 and
symbol count are recorded. No candidate Module.symvers or Ace3V CRC is used for
AOSP. The actual pristine Google resolved config must be separately enrolled;
these symbol tables alone do not make a profile build-ready or release-qualified.
6.18 having a reference does not imply SUSFS support or successful qualification.
