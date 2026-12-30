# AKVERIn sovelluskohtaiset R8-säännöt.
#
# Tavoite: pienennetään ja sekoitetaan kolmannen osapuolen koodi ja poistetaan käyttämätön koodi, jotta
# asennuspaketin purkaminen on työläämpää. Mitään toimintaa ei saa rikkoa, joten kaikki, mihin viitataan
# ajon aikana nimellä, säilytetään sellaisenaan:
#   - AKVERIn oma koodi (fi.akveri.app): Pythonin mittauskoodi kutsuu sillan metodeja nimellä (Chaquopy),
#     ja Android käynnistää Activityn ja palvelun nimellä. Nimet eivät saa muuttua.
#   - Chaquopy (Pythonin ja Androidin silta) ja Python-rajapinnat.
#   - usb-serial-for-android käyttää heijastusta ajureiden etsimiseen.
#   - Google Play Billing.

# AKVERIn oma koodi säilytetään kokonaan (nimet ja metodit ennallaan)
-keep class fi.akveri.app.** { *; }

# Chaquopy: Python-silta ja sen käyttämät luokat
-keep class com.chaquo.python.** { *; }
-keep class org.python.** { *; }
-dontwarn com.chaquo.python.**

# usb-serial-for-android etsii ajurit heijastuksella
-keep class com.hoho.android.usbserial.driver.** { *; }

# Google Play Billing
-keep class com.android.billingclient.api.** { *; }

# Androidin peruskomponentit, joihin viitataan manifestista
-keep public class * extends android.app.Activity
-keep public class * extends android.app.Service
-keep public class * extends android.content.BroadcastReceiver

# Alkuperäiset rivinumerot vikaraportteihin, mutta tiedostonimet piiloon
-keepattributes SourceFile,LineNumberTable
-renamesourcefileattribute SourceFile
