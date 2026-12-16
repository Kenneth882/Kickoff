# Live Rooms are kept in memory on one server

Live Room state stays in the memory of a single server process, so a restart or deploy ends every Game in progress. We accept that in version 1 because Games last about 15 minutes and it avoids running shared storage before anyone is playing. Room state sits behind a small interface so it can move to Redis later, which is what running more than one server would require.
