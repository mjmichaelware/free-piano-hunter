package app.freepianohunter.data

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import com.google.gson.Gson
import com.google.gson.reflect.TypeToken

class HunterDb(context: Context) : SQLiteOpenHelper(context, "hunter.db", null, 1) {
    private val gson = Gson()

    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL(
            """
            CREATE TABLE listings (
                key TEXT PRIMARY KEY,
                source TEXT,
                listing_id TEXT,
                title TEXT,
                url TEXT,
                price REAL,
                status TEXT,
                score INTEGER,
                notified INTEGER,
                first_seen TEXT,
                last_seen TEXT,
                payload TEXT
            )
            """.trimIndent(),
        )
        db.execSQL(
            """
            CREATE TABLE runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at TEXT,
                finished_at TEXT,
                trigger_name TEXT,
                complete INTEGER,
                summary TEXT
            )
            """.trimIndent(),
        )
        db.execSQL(
            """
            CREATE TABLE sources (
                name TEXT PRIMARY KEY,
                status TEXT,
                detail TEXT,
                checked INTEGER,
                last_scan TEXT
            )
            """.trimIndent(),
        )
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) = Unit

    fun getListing(key: String): Listing? {
        readableDatabase.rawQuery("SELECT payload, notified FROM listings WHERE key=?", arrayOf(key)).use { cursor ->
            if (!cursor.moveToFirst()) return null
            val listing = gson.fromJson(cursor.getString(0), Listing::class.java)
            listing.notified = cursor.getInt(1) == 1
            return listing
        }
    }

    fun upsert(listing: Listing, seenAt: String) {
        val existing = getListing(listing.key)
        listing.firstSeen = existing?.firstSeen ?: seenAt
        listing.lastSeen = seenAt
        listing.notified = existing?.notified == true || listing.notified
        val values = ContentValues().apply {
            put("key", listing.key)
            put("source", listing.source)
            put("listing_id", listing.id)
            put("title", listing.title)
            put("url", listing.url)
            put("price", listing.price)
            put("status", listing.status)
            put("score", listing.score)
            put("notified", if (listing.notified) 1 else 0)
            put("first_seen", listing.firstSeen)
            put("last_seen", listing.lastSeen)
            put("payload", gson.toJson(listing))
        }
        writableDatabase.insertWithOnConflict("listings", null, values, SQLiteDatabase.CONFLICT_REPLACE)
    }

    fun markNotified(key: String) {
        val listing = getListing(key) ?: return
        listing.notified = true
        upsert(listing, listing.lastSeen ?: listing.firstSeen ?: "")
    }

    fun listingsByStatus(status: String): List<Listing> {
        val out = mutableListOf<Listing>()
        readableDatabase.rawQuery(
            "SELECT payload, notified FROM listings WHERE status=? ORDER BY last_seen DESC",
            arrayOf(status),
        ).use { cursor ->
            while (cursor.moveToNext()) {
                val listing = gson.fromJson(cursor.getString(0), Listing::class.java)
                listing.notified = cursor.getInt(1) == 1
                out.add(listing)
            }
        }
        return out
    }

    fun saveSource(status: SourceStatus) {
        val values = ContentValues().apply {
            put("name", status.name)
            put("status", status.status)
            put("detail", status.detail)
            put("checked", status.checked)
            put("last_scan", status.lastScan)
        }
        writableDatabase.insertWithOnConflict("sources", null, values, SQLiteDatabase.CONFLICT_REPLACE)
    }

    fun sources(): List<SourceStatus> {
        val names = listOf("craigslist", "offerup", "trashnothing", "nextdoor")
        val found = mutableMapOf<String, SourceStatus>()
        readableDatabase.rawQuery("SELECT name, status, detail, checked, last_scan FROM sources", null).use { cursor ->
            while (cursor.moveToNext()) {
                found[cursor.getString(0)] = SourceStatus(
                    cursor.getString(0),
                    cursor.getString(1),
                    cursor.getString(2) ?: "",
                    cursor.getInt(3),
                    cursor.getString(4),
                )
            }
        }
        return names.map { found[it] ?: SourceStatus(it, "never", "Not scanned yet", 0, null) }
    }

    fun recordRun(started: String, finished: String, trigger: String, complete: Boolean, summary: String) {
        val values = ContentValues().apply {
            put("started_at", started)
            put("finished_at", finished)
            put("trigger_name", trigger)
            put("complete", if (complete) 1 else 0)
            put("summary", summary)
        }
        writableDatabase.insert("runs", null, values)
    }

    fun runs(limit: Int = 50): List<ScanRun> {
        val out = mutableListOf<ScanRun>()
        readableDatabase.rawQuery(
            "SELECT id, started_at, finished_at, trigger_name, complete, summary FROM runs ORDER BY id DESC LIMIT ?",
            arrayOf(limit.toString()),
        ).use { cursor ->
            while (cursor.moveToNext()) {
                out.add(
                    ScanRun(
                        cursor.getLong(0),
                        cursor.getString(1),
                        cursor.getString(2),
                        cursor.getString(3),
                        cursor.getInt(4) == 1,
                        cursor.getString(5) ?: "",
                    ),
                )
            }
        }
        return out
    }

    fun lastRun(): ScanRun? = runs(1).firstOrNull()

    fun imageList(json: String?): List<String> {
        if (json.isNullOrBlank()) return emptyList()
        val type = object : TypeToken<List<String>>() {}.type
        return gson.fromJson(json, type)
    }
}
