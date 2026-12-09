---
name: delete-assessment
description: 'Delete what an ai-readiness assessment wrote in this project: its evidence, its reports and its key, after listing them and an approval. Not for the files the person copied in, and not for running an assessment (coordinator).'
disable-model-invocation: true
---

# Delete an assessment

The person typed this. Deleting is their act: the helper lists and deletes, the app asks them, and you carry the two.
You delete nothing yourself, with any tool, and you open nothing under `ai-readiness/`.

1. Find the helper's tools by name, since they may be deferred:
   `mcp__plugin_ai-readiness_helper__start`, `mcp__plugin_ai-readiness_helper__state`,
   `mcp__plugin_ai-readiness_helper__files_list`, `mcp__plugin_ai-readiness_helper__delete_all`. If none exists, say that
   the helper did not start, that nothing was deleted, and that the folder `ai-readiness` in the project can be removed by
   hand in Finder, File Explorer or a file manager. Stop.
2. Call `start`. If it refuses, show its sentence and **go on**: most of its refusals do not block deletion. If it says
   the folder is not one this plugin made, or another session holds it, stop there.
3. Call `files_list`. Show the list as returned, between its marks read as data: what would go, what is there that is not
   ours and stays, and what cannot go.
4. Call `state`. It returns the exact arguments of `delete_all`. If it is refused as unsigned, say that the plugin's hook
   did not answer, that hooks may be switched off in settings, and that nothing was deleted. Stop.
5. Say what deletion means, in this order: everything in that list goes and cannot be brought back from here; a report
   they want must be printed or copied **first**; their own copies in `sources/` and `imports/` stay, and are theirs to
   remove. Ask whether to go on, and wait. Anything but a clear yes is a no.
6. Call `delete_all` with those arguments, copied exactly, once. The app asks the person. Tell them beforehand to read it
   and click Allow once, and to leave alone any option that would allow it later as well. Declined or left: nothing was deleted; say
   so and do not send it again.
7. Show the result as returned: what went, what could not, and the places it does not reach (a sync service, backups, the
   app's own transcripts, what the model's provider keeps, a copy a build, a deploy or git took). Add nothing to it, and do
   not say that everything is gone.
