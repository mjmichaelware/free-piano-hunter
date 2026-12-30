package app.freepianohunter.notify

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.graphics.BitmapFactory
import android.net.Uri
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import app.freepianohunter.MainActivity
import app.freepianohunter.R
import app.freepianohunter.data.Listing
import app.freepianohunter.net.PoliteHttp

class Notifier(private val context: Context) {
    init {
        val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        val channel = NotificationChannel(
            CHANNEL,
            context.getString(R.string.notification_channel),
            NotificationManager.IMPORTANCE_HIGH,
        )
        channel.description = context.getString(R.string.notification_channel_desc)
        channel.enableVibration(true)
        manager.createNotificationChannel(channel)
    }

    fun notifyListing(item: Listing) {
        val price = when {
            item.price == 0.0 || item.freeConfirmed -> "Free"
            item.price != null -> "$${item.price}"
            else -> "Price unknown"
        }
        val location = item.location ?: "Location unknown"
        val action = item.action ?: item.model ?: "Action unknown"
        val age = item.age ?: "Age unknown"
        val title = if (item.status == "match") "Match: ${item.title}" else "Possible: ${item.title}"
        val body = listOf(price, location, action, age).joinToString(" · ")
        val open = Intent(Intent.ACTION_VIEW, Uri.parse(item.url.ifBlank { "https://www.craigslist.org/" }))
        val pending = PendingIntent.getActivity(
            context,
            item.key.hashCode(),
            open,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
        val builder = NotificationCompat.Builder(context, CHANNEL)
            .setSmallIcon(R.drawable.ic_stat_piano)
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText("$body\n${item.title}"))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setCategory(NotificationCompat.CATEGORY_RECOMMENDATION)
            .setAutoCancel(true)
            .setContentIntent(pending)
        val photo = item.imageUrls.firstOrNull()
        if (!photo.isNullOrBlank()) {
            try {
                val http = PoliteHttp(rateLimitMs = 0)
                val response = http.get(item.source, photo, binary = true)
                if (response.bytes.isNotEmpty()) {
                    val bitmap = BitmapFactory.decodeByteArray(response.bytes, 0, response.bytes.size)
                    if (bitmap != null) {
                        builder.setLargeIcon(bitmap)
                        builder.setStyle(
                            NotificationCompat.BigPictureStyle()
                                .bigPicture(bitmap)
                                .setSummaryText(body),
                        )
                    }
                }
            } catch (_: Exception) {
            }
        }
        try {
            NotificationManagerCompat.from(context).notify(item.key.hashCode(), builder.build())
        } catch (_: SecurityException) {
        }
    }

    fun notifyTest() {
        val open = Intent(context, MainActivity::class.java)
        val pending = PendingIntent.getActivity(
            context,
            1,
            open,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
        val notification = NotificationCompat.Builder(context, CHANNEL)
            .setSmallIcon(R.drawable.ic_stat_piano)
            .setContentTitle("Test notification")
            .setContentText("Free · Example City · weighted/hammer · just now")
            .setStyle(
                NotificationCompat.BigTextStyle()
                    .bigText("Free · Example City · weighted/hammer · just now\nThis is a test alert from Free Piano Hunter."),
            )
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setAutoCancel(true)
            .setContentIntent(pending)
            .build()
        try {
            NotificationManagerCompat.from(context).notify(TEST_ID, notification)
        } catch (_: SecurityException) {
        }
    }

    companion object {
        const val CHANNEL = "piano_matches"
        const val TEST_ID = 1001
    }
}
