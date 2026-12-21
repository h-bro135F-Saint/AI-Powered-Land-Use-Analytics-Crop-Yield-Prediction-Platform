# TerraYeld 2 user guide

TerraYeld 2 helps you judge a piece of land anywhere in Saudi Arabia's 13 regions. It answers five questions: is the land usable for farming, which crops suit it, how much they could produce, how much irrigation water they need, and what could limit production.

Every number is an estimate built from open satellite, weather, soil and farm statistics. Use it to support decisions together with a soil test and local advice, not as a certified assessment.

## Try it in one minute

1. Open the app and choose **Log in**.
2. Press **Try the demo account**. It signs you in as a demo farmer who already has three farms (two in Qassim and one in Wadi Al-Dawasir) and saved analyses.
3. Look around the dashboard, then run any analysis yourself.

| Demo account | Email | Password |
|---|---|---|
| Farmer | demo.farmer@terrayeld.app | TerraDemo2026 |
| Consultant | demo.consultant@terrayeld.app | TerraDemo2026 |

The demo accounts are shared with everyone who tries the app, so do not save private farm details there. Create your own account for real work.

## Create your account

1. Choose **Create account**.
2. Enter your name, email and a password of at least 8 characters, and pick your role (farmer, consultant or researcher).
3. You are signed in and taken to the dashboard.

Switch between English and Arabic at any time with the language button at the top. Reports download in the language the app is shown in.

## Picking a location

Every analysis starts with a point on the map. You can:

* **Choose a region** from the list. The map moves to a typical farming area in that region.
* **Click the map** on your field. The red marker shows the chosen point.
* **Type the latitude and longitude** if you know them.

Points outside Saudi Arabia are refused. Use the layer button on the map to switch between satellite imagery and a street map.

## Dashboard

The dashboard shows your farms, how many analyses you have run, the average suitability of your top crops, the average irrigation need, a map of your farms and your latest analyses. Click a recent analysis to go to the page where it was made; the full result is in Reports.

## Land analysis

Shows what covers the land around a point, from Sentinel-2 satellite images (10 m pixels).

1. Pick the location.
2. Leave the dates as they are (the last 60 days) or choose another window.
3. Keep the cloud limit at 20% unless no image is found.
4. Press **Run analysis**. It usually takes 5 to 20 seconds.

You get the share of the 2 km × 2 km window that is water, dense vegetation, sparse vegetation, built-up and bare ground, the mean NDVI (how green the land is), and a coloured map overlay.

**Good to know:** NDVI shows that plants are there, not how much they will yield. If you see "No cloud-free Sentinel-2 image", widen the dates or raise the cloud limit. Vegetation in the mountain regions (Asir, Al-Baha, Jazan) is harder to read than in the centre.

## Crop recommendation

Ranks 11 crops (wheat, barley, tomato, potato, onion, alfalfa, date palm, sorghum, grapes, olives and citrus) for the site.

1. Pick the region and the field on the map. The region's typical topsoil (pH, texture) is filled in, and salinity is read from the soil salinity map at the exact point you pick.
2. If you have a soil test, enter your own **pH** and **salinity (ECe)**. These two matter most.
3. Optionally enter the water you can supply per hectare per season and your irrigation method.
4. Press **Run analysis**.

Each crop gets a score out of 100 and a class from Highly suitable to Unsuitable, the best planting month, the season temperature and the water it needs. The bars show which factor (salinity, temperature, pH, water, texture) limits each crop.

## Yield prediction

Estimates the yield you can expect for a season, with a range.

Yield prediction covers wheat, barley, date palm, tomato, potato and onion.

1. Pick the field, the crop and the area in hectares.
2. Leave the harvest year empty for next season, or choose one.
3. Optionally enter soil salinity (ECe) to apply a salinity penalty.
   For date palm you can also enter your number of fruitful palms: production is then your palm count times the dates per palm in your region (from GASTAT), which is steadier than a per-hectare figure.
4. Press **Run analysis**.

You get the expected yield in tonnes per hectare, the likely range, and the total production for your area. The model is trained on Saudi and regional production statistics, so it predicts a regional expectation for the season, not the result of one particular field. Your own management can move the real yield well above or below it.

## Water analytics

Estimates how much irrigation water a crop needs, using the FAO-56 method and NASA POWER weather.

1. Pick the field, the crop, the planting date, the irrigation method and the area.
2. Press **Run analysis**.

You get the seasonal crop water use, the net irrigation after rain, the gross irrigation after losses of your irrigation method (in m³ per hectare and for the whole field), the peak daily use, and a daily chart. Future seasons use a typical year from the last 10 years of weather; past seasons use the weather that actually happened.

**Good to know:** saline water needs extra water for leaching, which is not included. Alfalfa results cover one cutting cycle; a year has several, so multiply for the whole year. Date palm results cover a full year.

## Map explorer

Shows your farms and analyses on one map. To add a farm, choose **Add a farm**, click the map to place it, then give it a name and an area.

## Field notes

Write down what you see and do on the farm: irrigation, fertilizer, pests, planting, harvest. Pick a type, a farm and a date, write the note, and choose **Add my location** to tag where you are standing.

* Notes are saved on your phone and work **without internet**, so you can write them in the field and read them later.
* Search notes or show one farm at a time. **Export CSV** gives a file that opens in Excel with Arabic intact.
* Notes stay on the device you wrote them on and are not sent to TerraYeld. Export them if you change phones.

## Install on your phone

TerraYeld can be installed like an app. It then opens from its own icon, full screen, and starts even with no signal.

* **Android (Chrome or Samsung Internet):** open the site and tap **Install app** at the top, or the browser menu ⋮ and **Install app**.
* **iPhone or iPad (Safari):** tap the Share button, then **Add to Home Screen**, then **Add**.
* **Computer (Chrome or Edge):** click **Install app** at the top, or the install icon in the address bar.

With no connection you can open the app and use field notes; the analyses need internet. When a new version is out, the app shows **Reload** to update.

## Reports

Every analysis you run is saved here.

* **Download PDF** for one analysis: a formatted report with maps and charts.
* Tick several analyses and choose **Export to Excel** to get one workbook with all of them.
* **Saudi regions overview** downloads a PDF with maps of all 13 regions (elevation, topsoil and regional yields of wheat, barley and date palm).

Reports come in English or Arabic, matching the app's language.

## Settings

Change the language and see your account details.

## When something goes wrong

| Message | What to do |
|---|---|
| The point is outside Saudi Arabia | Pick a point inside the Kingdom. |
| The NASA POWER weather service could not be reached | The weather source is busy. Wait a few minutes and try again. |
| The Sentinel-2 satellite catalogue could not be reached | The satellite source is busy. Wait a few minutes and try again. |
| No cloud-free Sentinel-2 image | Widen the date window or raise the cloud limit. |
| Too many requests, slow down | Wait one minute before the next analysis. |
| You are sent back to the login page | Your session ended after some hours. Log in again. |

## Where the data comes from

* Weather: NASA POWER daily data
* Satellite images: Sentinel-2 L2A (Copernicus), through Earth Search on AWS
* Land cover labels for training: ESA WorldCover
* Soil: ISRIC SoilGrids (pH, texture) and the ISRIC global soil salinity map
* Elevation: Copernicus DEM
* Production statistics: FAOSTAT and GASTAT (Saudi General Authority for Statistics)
* Water method: FAO Irrigation and Drainage Paper 56

## Send us feedback

Tap **Feedback** at the bottom of any page to tell us what works, what is broken or what you would like added. You can write in Arabic or English, and you do not need an account. Add a phone number or email only if you want a reply. We count visits anonymously, without cookies.
