// The jobsearch mod's session-state contract (dev #1144). `claude plugin validate` holds every state key hooks/register.ts names
// to this file. One value: whether the coordinator armed the background-run watcher in THIS session, and the pending count the
// watcher last saw. The host keeps it across a reload or update of the plugin's code (the module's own variables do not
// survive one), so the mod can put the watcher back; it holds no profile data, only a flag and a count.
// (No dollar sign anywhere in this file: check_mod_surface rule 1 keeps mods API calls out of every file but the listed module.)
declare module 'claude-code' {
  interface PluginState {
    jobsearch: { watch: { armed: boolean; unacked: number } }
  }
}
