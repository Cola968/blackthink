Set process error mode before spawning the engine or fastchess process.
Non-Windows is a no-op, preserving all gameplay and draw semantics.
This reduces blocking Windows critical-error dialogs but does not fix a missing
DLL or an access violation (including the Cinnamon crash). A child process may
override its mode; failures and timeouts still invalidate the affected match.
Run a deliberately failed disposable engine on the owner PC to verify no modal
block. Never classify a crash as a valid draw or delete raw games.
