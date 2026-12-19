# T158 material-reference prototype checkpoint

Status: work in progress, not deployed. Saved at JJ's request before shutdown.

Implemented an active slides/minutes picker, matching submitted-ID validation,
group-list add action, and management-page owner/revision display. Initial scope
is working-group recipients. Existing document records and their owning groups
are retained.

Validation so far: Python syntax and diff whitespace checks only. Runtime,
permission, CSRF, duplicate-submission, removal, and autocomplete integration
tests for this new implementation have NOT been completed.

Known next checks:

- Exercise the form with actual chair, participant, unrelated manager, and
  Secretariat fixtures, with CSRF enforcement enabled.
- Reject invalid types, deleted materials, and mixed valid/invalid selections.
- Verify repeated adds and removal leave the original document unchanged.
- Check the management template and autocomplete response in a browser.
- Review transaction/locking behavior when creating a group's first list.
- Add the recipient-facing related-materials display and search inclusion in
  later slices; those are not implemented here.

The live demonstration checkout, homepage, hierarchy, and database were not
changed by this prototype work. The code lives on a separate branch/checkout.

Next: add and run isolated Django tests before considering deployment.
