# Privacy and your data: architecture-studio

architecture-studio works on your own PC. It has no account and no server, and it collects nothing about you.

## What it reads

- In Rhino, InDesign and Revit: the open model or project, only for the job you ask for. It reads the names of layers, views, sheets and layouts, and for a laser check the lines, arcs, circles and polylines.
- In your project folder: the images you choose for a board, and its own files in `.architecture-studio`.
- From Windows: which of the three programs are installed and open, and where your Documents folder is.
- **Only for a problem report:** your account name, your name, email and repository as git knows them, and the names of the files, sheets, views and layers in the project. It uses them to refuse a report that holds one.

## What it writes

- New files in your project: boards, PDFs, images, and cleaned copies of models.
- `.architecture-studio` in your project: your saved answers, the plans and jobs, a list of the files it made, and earlier versions of files it replaced. You can delete the folder; it then no longer knows which files it made.
- For Revit: one folder in Documents, `architecture-studio for Revit`, with the graph you run and the last job.

It never saves or changes your Rhino model or Revit project. It changes an InDesign document only if it made it.

## What leaves your PC

- **To your AI provider, through the app you use:** what you type, and what the jobs print: counts, results, captions, and the names of files, layers, sheets and views. Your drawings are not sent by the jobs. The AI is told not to open them unless you ask, but the plugin cannot prevent it. What the provider keeps, or uses to improve its models, is set by that provider's terms.
- **To GitHub, only if you say yes to a problem report.** A report is public. You are shown the exact text first, and the app asks again before it is filed. It holds your words, the job, a stop code from a fixed list, and versions of the plugin, Python and the programs. A script refuses a report that holds a path, an address, a key, your name, or the name of a file, sheet or layer in the project. It cannot recognize everything, so read it.

Nothing else is sent anywhere.

## Questions

Open an issue at https://github.com/crinaro/marketplace/issues, without anything private in it.
