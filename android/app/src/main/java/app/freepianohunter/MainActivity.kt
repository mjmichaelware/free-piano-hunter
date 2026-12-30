package app.freepianohunter

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.PowerManager
import android.provider.Settings
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView
import androidx.work.WorkInfo
import androidx.work.WorkManager
import app.freepianohunter.data.AppSettings
import app.freepianohunter.data.HunterDb
import app.freepianohunter.data.Listing
import app.freepianohunter.data.ScanRun
import app.freepianohunter.data.SettingsStore
import app.freepianohunter.notify.Notifier
import app.freepianohunter.scan.ScanScheduler
import com.google.android.material.bottomnavigation.BottomNavigationView
import com.google.android.material.tabs.TabLayout
import com.google.android.material.textfield.TextInputEditText

class MainActivity : AppCompatActivity() {
    private lateinit var content: FrameLayout
    private lateinit var settingsStore: SettingsStore
    private val notifyPermission = registerForActivityResult(ActivityResultContracts.RequestPermission()) { }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        settingsStore = SettingsStore(this)
        content = findViewById(R.id.content)
        findViewById<BottomNavigationView>(R.id.bottom_nav).setOnItemSelectedListener { item ->
            when (item.itemId) {
                R.id.nav_dashboard -> showDashboard()
                R.id.nav_listings -> showListings("match")
                R.id.nav_history -> showHistory()
                R.id.nav_settings -> showSettings()
            }
            true
        }
        requestNotificationPermission()
        ScanScheduler.ensurePeriodic(this)
        showDashboard()
        WorkManager.getInstance(this).getWorkInfosForUniqueWorkLiveData("piano-scan-manual")
            .observe(this) { infos ->
                if (infos?.any { it.state == WorkInfo.State.SUCCEEDED || it.state == WorkInfo.State.FAILED } == true) {
                    if (content.findViewById<View>(R.id.scan_now) != null) showDashboard()
                }
            }
    }

    override fun onResume() {
        super.onResume()
        if (content.findViewById<View>(R.id.scan_now) != null) showDashboard()
    }

    private fun showDashboard() {
        content.removeAllViews()
        val view = layoutInflater.inflate(R.layout.screen_dashboard, content, false)
        content.addView(view)
        val db = HunterDb(this)
        val last = db.lastRun()
        view.findViewById<TextView>(R.id.last_scan).text =
            if (last == null) "Last scan: never" else "Last scan: ${last.finishedAt} (${last.trigger})"
        val running = WorkManager.getInstance(this)
            .getWorkInfosForUniqueWork("piano-scan-manual").get()
            .any { it.state == WorkInfo.State.RUNNING || it.state == WorkInfo.State.ENQUEUED }
        view.findViewById<TextView>(R.id.scan_state).text = when {
            running -> "Scan running…"
            last == null -> "Idle. Save a ZIP in Settings, then tap Scan now."
            last.complete -> last.summary
            else -> "Last scan had source failures. ${last.summary}"
        }
        val list = view.findViewById<LinearLayout>(R.id.source_list)
        list.removeAllViews()
        for (source in db.sources()) {
            val row = layoutInflater.inflate(R.layout.item_source, list, false)
            row.findViewById<TextView>(R.id.source_name).text = source.name.replaceFirstChar { it.uppercase() }
            val why = if (source.status == "ok") "ok" else "${source.status}: ${source.detail}"
            row.findViewById<TextView>(R.id.source_status).text =
                "$why · ${source.checked} listings checked · last scan ${source.lastScan ?: "never"}"
            row.findViewById<TextView>(R.id.source_status).setTextColor(
                ContextCompat.getColor(this, if (source.status == "ok") R.color.ok else R.color.fail),
            )
            list.addView(row)
        }
        db.close()
        view.findViewById<Button>(R.id.scan_now).setOnClickListener {
            if (!settingsStore.load().hasZip) {
                Toast.makeText(this, "Enter a ZIP code in Settings first.", Toast.LENGTH_LONG).show()
                showSettings()
                return@setOnClickListener
            }
            ScanScheduler.scanNow(this)
            Toast.makeText(this, "Scan started", Toast.LENGTH_SHORT).show()
            view.findViewById<TextView>(R.id.scan_state).text = "Scan running…"
        }
        view.findViewById<Button>(R.id.test_notification).setOnClickListener {
            requestNotificationPermission()
            Notifier(this).notifyTest()
            Toast.makeText(this, "Test notification sent", Toast.LENGTH_SHORT).show()
        }
        view.findViewById<Button>(R.id.open_ksl).setOnClickListener {
            openUrl("https://classifieds.ksl.com/v2/search/cat/FREE/keyword/piano")
        }
        view.findViewById<Button>(R.id.open_facebook).setOnClickListener {
            val city = settingsStore.load().facebookCity.ifBlank { settingsStore.load().citySlug }
            val url = if (city.isBlank()) {
                "https://www.facebook.com/marketplace/search?query=piano&maxPrice=1"
            } else {
                "https://www.facebook.com/marketplace/$city/search?query=piano&maxPrice=1"
            }
            openUrl(url)
        }
    }

    private fun showListings(status: String) {
        content.removeAllViews()
        val view = layoutInflater.inflate(R.layout.screen_listings, content, false)
        content.addView(view)
        val tabs = view.findViewById<TabLayout>(R.id.listing_tabs)
        tabs.addTab(tabs.newTab().setText(R.string.matches).setTag("match"))
        tabs.addTab(tabs.newTab().setText(R.string.possible).setTag("possible"))
        tabs.addTab(tabs.newTab().setText(R.string.rejected).setTag("rejected"))
        val recycler = view.findViewById<RecyclerView>(R.id.listing_list)
        recycler.layoutManager = LinearLayoutManager(this)
        val empty = view.findViewById<TextView>(R.id.listings_empty)
        fun bind(which: String) {
            val db = HunterDb(this)
            val rows = db.listingsByStatus(which)
            db.close()
            empty.visibility = if (rows.isEmpty()) View.VISIBLE else View.GONE
            recycler.adapter = ListingAdapter(rows) { listing ->
                if (listing.url.isNotBlank()) openUrl(listing.url)
            }
        }
        tabs.addOnTabSelectedListener(object : TabLayout.OnTabSelectedListener {
            override fun onTabSelected(tab: TabLayout.Tab) = bind(tab.tag as String)
            override fun onTabUnselected(tab: TabLayout.Tab) = Unit
            override fun onTabReselected(tab: TabLayout.Tab) = Unit
        })
        val index = listOf("match", "possible", "rejected").indexOf(status).coerceAtLeast(0)
        tabs.getTabAt(index)?.select()
        bind(status)
    }

    private fun showHistory() {
        content.removeAllViews()
        val view = layoutInflater.inflate(R.layout.screen_history, content, false)
        content.addView(view)
        val db = HunterDb(this)
        val rows = db.runs()
        db.close()
        view.findViewById<TextView>(R.id.history_empty).visibility = if (rows.isEmpty()) View.VISIBLE else View.GONE
        val recycler = view.findViewById<RecyclerView>(R.id.history_list)
        recycler.layoutManager = LinearLayoutManager(this)
        recycler.adapter = HistoryAdapter(rows)
    }

    private fun showSettings() {
        content.removeAllViews()
        val view = layoutInflater.inflate(R.layout.screen_settings, content, false)
        content.addView(view)
        val current = settingsStore.load()
        view.findViewById<TextInputEditText>(R.id.input_zip).setText(current.zip)
        view.findViewById<TextInputEditText>(R.id.input_radius).setText(current.radiusMiles.toString())
        view.findViewById<TextInputEditText>(R.id.input_city).setText(current.citySlug)
        view.findViewById<TextInputEditText>(R.id.input_offerup).setText(current.offerupCity)
        view.findViewById<TextInputEditText>(R.id.input_trash).setText(current.trashnothingGroup)
        view.findViewById<TextInputEditText>(R.id.input_nextdoor).setText(current.nextdoorCity)
        view.findViewById<TextInputEditText>(R.id.input_facebook).setText(current.facebookCity)
        val status = view.findViewById<TextView>(R.id.settings_status)
        view.findViewById<Button>(R.id.save_settings).setOnClickListener {
            val zip = view.findViewById<TextInputEditText>(R.id.input_zip).text?.toString()?.trim().orEmpty()
            val radius = view.findViewById<TextInputEditText>(R.id.input_radius).text?.toString()?.toDoubleOrNull() ?: 5.0
            val city = view.findViewById<TextInputEditText>(R.id.input_city).text?.toString()?.trim().orEmpty()
            if (!zip.matches(Regex("\\d{5}(-\\d{4})?"))) {
                status.text = "Enter a 5-digit ZIP code."
                return@setOnClickListener
            }
            if (radius <= 0) {
                status.text = "Radius must be greater than 0."
                return@setOnClickListener
            }
            settingsStore.save(
                AppSettings(
                    zip = zip,
                    radiusMiles = radius,
                    citySlug = city,
                    offerupCity = view.findViewById<TextInputEditText>(R.id.input_offerup).text?.toString()?.trim().orEmpty(),
                    trashnothingGroup = view.findViewById<TextInputEditText>(R.id.input_trash).text?.toString()?.trim().orEmpty(),
                    nextdoorCity = view.findViewById<TextInputEditText>(R.id.input_nextdoor).text?.toString()?.trim().orEmpty(),
                    facebookCity = view.findViewById<TextInputEditText>(R.id.input_facebook).text?.toString()?.trim().orEmpty(),
                    lat = 0.0,
                    lon = 0.0,
                ),
            )
            status.text = "Saved. Background scans use this ZIP, radius, and city slug."
        }
        view.findViewById<Button>(R.id.allow_notifications).setOnClickListener { requestNotificationPermission() }
        view.findViewById<Button>(R.id.battery_unrestricted).setOnClickListener { requestUnrestrictedBattery() }
    }

    private fun requestNotificationPermission() {
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) {
            notifyPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
    }

    private fun requestUnrestrictedBattery() {
        val pm = getSystemService(PowerManager::class.java)
        if (!pm.isIgnoringBatteryOptimizations(packageName)) {
            val intent = Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS).apply {
                data = Uri.parse("package:$packageName")
            }
            startActivity(intent)
        } else {
            Toast.makeText(this, "Battery use is already unrestricted.", Toast.LENGTH_SHORT).show()
        }
    }

    private fun openUrl(url: String) {
        startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
    }
}

private class ListingAdapter(
    private val rows: List<Listing>,
    private val onClick: (Listing) -> Unit,
) : RecyclerView.Adapter<ListingAdapter.Holder>() {
    class Holder(view: View) : RecyclerView.ViewHolder(view) {
        val title: TextView = view.findViewById(R.id.listing_title)
        val meta: TextView = view.findViewById(R.id.listing_meta)
        val reason: TextView = view.findViewById(R.id.listing_reason)
    }

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): Holder {
        val view = LayoutInflater.from(parent.context).inflate(R.layout.item_listing, parent, false)
        return Holder(view)
    }

    override fun getItemCount(): Int = rows.size

    override fun onBindViewHolder(holder: Holder, position: Int) {
        val item = rows[position]
        holder.title.text = item.title
        val price = if (item.price == 0.0 || item.freeConfirmed) "Free" else item.price?.let { "$$it" } ?: "Price unknown"
        holder.meta.text = listOf(
            item.source,
            price,
            item.location ?: "Location unknown",
            item.action ?: item.model ?: "Action unknown",
            item.age ?: "Age unknown",
        ).joinToString(" · ")
        holder.reason.text = item.reasons
        holder.itemView.setOnClickListener { onClick(item) }
    }
}

private class HistoryAdapter(private val rows: List<ScanRun>) : RecyclerView.Adapter<HistoryAdapter.Holder>() {
    class Holder(view: View) : RecyclerView.ViewHolder(view) {
        val whenView: TextView = view.findViewById(R.id.history_when)
        val summary: TextView = view.findViewById(R.id.history_summary)
    }

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): Holder {
        val view = LayoutInflater.from(parent.context).inflate(R.layout.item_history, parent, false)
        return Holder(view)
    }

    override fun getItemCount(): Int = rows.size

    override fun onBindViewHolder(holder: Holder, position: Int) {
        val item = rows[position]
        holder.whenView.text = "${item.startedAt} · ${item.trigger}"
        holder.summary.text = (if (item.complete) "ok" else "failed") + " · " + item.summary
    }
}
