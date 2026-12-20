// UI strings in English and Arabic. Placeholders in {braces} are filled by t(key, vars).
// Text that comes from the API (notes, caveats, method descriptions, data sources)
// is shown as the API returns it, in English, marked lang="en".
export const STRINGS = {
  en: {
    brand: 'TerraYeld 2',
    dashboard: 'Dashboard', land: 'Land Analysis', crops: 'Crop Recommendation', yield: 'Yield Prediction',
    water: 'Water Analytics', map: 'Map Explorer', reports: 'Reports', settings: 'Settings',
    login: 'Log in', register: 'Create account', logout: 'Log out', email: 'Email', password: 'Password', fullName: 'Full name',
    run: 'Run analysis', running: 'Working…', save: 'Save', latitude: 'Latitude', longitude: 'Longitude',
    pickOnMap: 'Click the map to pick a location', disclaimer: 'Estimates are decision support with uncertainty, not a certified assessment.',
    heroTitle: 'Agricultural intelligence for Saudi land',
    heroText: 'Check land suitability, rank crops, estimate yield and plan irrigation water with open satellite, weather and agricultural data. Covers all 13 Saudi regions.',
    getStarted: 'Get started', language: 'Language',
    loading: 'Loading…', retry: 'Try again', optional: 'Optional', openMenu: 'Open menu', closeMenu: 'Close menu',
    coverage: 'Coverage:', allRegions: 'all 13 Saudi regions',
    genericError: 'Something went wrong', networkError: 'Cannot reach the server. Check your connection and try again.',
    outsideSaudi: 'The point is outside Saudi Arabia. Pick a location inside the Kingdom.',
    apiTextNote: 'Model notes are in English.',

    // landing
    landingKicker: 'Saudi Arabia · all 13 regions', howItWorks: 'How it works', fiveQuestions: 'Five questions it answers',
    q1: 'Is this land suitable for agriculture?', q2: 'Which crops suit it best?', q3: 'How much could it produce?', q4: 'How much water will the crop need?', q5: 'What could limit production?',
    whatsIn: "What's in the platform",
    f1t: 'Land analysis', f1: 'Sentinel-2 vegetation, water, built-up and bare-ground shares around any point in the 13 regions, with a map overlay.',
    f2t: 'Crop recommendation', f2: 'Ranks 11 crops, from wheat and dates to sorghum, grapes, olives and citrus, on salinity, temperature, pH, texture and water, using each region’s soil and altitude.',
    f3t: 'Yield prediction', f3: 'Season-level yield expectations with an uncertainty range, trained on FAOSTAT and Saudi regional statistics.',
    f4t: 'Water requirement', f4: 'FAO-56 Penman-Monteith crop water use, daily and seasonal, in mm and m³ per hectare.',
    f5t: 'Reports', f5: 'Download any analysis as PDF, or several together as an Excel workbook.',
    s1t: 'Pick a location', s1: 'Choose a region, click your land on the satellite map or type its coordinates.',
    s2t: 'Add what you know', s2: 'Soil test values, water you can supply, irrigation method.',
    s3t: 'Get answers with ranges', s3: 'Suitability, water need and yield, each with its assumptions and limits shown.',
    openData: 'Built on open data: NASA POWER weather, FAOSTAT and GASTAT production statistics, SoilGrids soil maps, Copernicus DEM and Sentinel-2 imagery, with FAO-56 water methods. Results are estimates with stated uncertainty, meant to support decisions alongside soil tests and local expertise.',

    // auth
    role: 'Role', farmer: 'Farmer', consultant: 'Consultant', researcher: 'Researcher', min8: 'At least 8 characters',
    noAccount: 'No account yet?', haveAccount: 'Already have an account?',

    // regions
    region: 'Region', chooseRegion: 'Choose a region…', nearestRegion: 'Nearest to the map point',
    zone_central: 'Centre', zone_east: 'East', zone_west: 'West', zone_north: 'North', zone_south: 'South',
    regionsHint: 'All 13 regions: centre, east, west, north and south.',

    // dashboard
    yieldUntrained: 'The yield model has not been trained on real data yet, so yield prediction is unavailable. Water, crop and land analyses work now.',
    registeredFarms: 'Registered farms', haTotal: '{n} ha in total', analysesRun: 'Analyses run', yieldLand: '{y} yield · {l} land',
    avgTopSuit: 'Avg. top suitability', nRecs: '{n} recommendations', avgGross: 'Avg. gross irrigation', nWater: '{n} water estimates',
    yourLocations: 'Your locations', mostRecommended: 'Most recommended crops', runARec: 'Run a crop recommendation to see results here.',
    recentAnalyses: 'Recent analyses', noAnalyses: 'No analyses yet.',
    kind_recommendation: 'Crop recommendation', kind_water: 'Water requirement', kind_yield: 'Yield prediction', kind_land: 'Land analysis',

    // land
    locWindow: 'Location and imagery window',
    landRegionHint: 'All 13 regions: centre, east, west, north and south. Choosing one moves the map to a farming area there; click the map to pick the exact point.',
    from: 'From', to: 'To', maxCloud: 'Max cloud %', readingS2: 'Reading Sentinel-2…',
    landIntro: 'Analyses a 2 km × 2 km Sentinel-2 window (10 m pixels) around the point, using the clearest scene in the date range.',
    meanNdvi: 'Mean NDVI', p90: '90th percentile {v}', vegCover: 'Vegetation cover', clearPixels: '{v}% clear pixels',
    landCoverIn: 'Land cover · {r}', landCoverWindow: 'Land cover in the window', cloudPct: '{v}% cloud',
    ndviNote: 'NDVI shows vegetation presence, not yield.',
    cls_water: 'Water', cls_dense_vegetation: 'Dense vegetation', cls_sparse_vegetation: 'Sparse vegetation', cls_built_up: 'Built-up', cls_bare: 'Bare ground',

    // crops
    siteSoil: 'Site and soil',
    cropsRegionHint: 'All 13 regions. Choosing one moves the map to a farming area there and fills in its typical topsoil; replace them with your lab results.',
    elevationM: '{v} m elevation', topsoil: 'topsoil pH {ph}, sand {sand}% / silt {silt}% / clay {clay}% (SoilGrids)', noSoil: 'no regional soil data, generic defaults',
    salinityNoMap: 'Salinity has no regional map: use your lab ECe.',
    salinityMap: 'Salinity from the global salinity map: about {v} dS/m (coarse, about 70% accurate). Use your lab ECe if you have one.',
    soilPh: 'Soil pH', soilEce: 'Soil salinity ECe (dS/m)', soilTexture: 'Soil texture', irrigation: 'Irrigation',
    waterAvail: 'Water available (m³/ha/season)', seasonTemp: 'Season mean temp. (°C)', seasonTempHint: 'Optional: default uses NASA POWER',
    cropsIntro: 'Pick a region or click your field on the map, then enter your soil test values. Salinity and pH matter most. Each crop is scored at every month it can be planted, and the best month is shown.',
    suitByCrop: 'Suitability by crop', climate: 'Climate: {v}', score: 'Score',
    plantingLine: 'Planting {date} · season mean {temp} °C · water need {water} m³/ha',
    tex_sand: 'Sand', tex_loamy_sand: 'Loamy sand', tex_sandy_loam: 'Sandy loam', tex_loam: 'Loam', tex_clay_loam: 'Clay loam', tex_clay: 'Clay',
    irr_center_pivot: 'Centre pivot', irr_drip: 'Drip', irr_sprinkler: 'Sprinkler', irr_surface: 'Surface / flood',
    fac_salinity: 'Salinity', fac_temperature: 'Temperature', fac_ph: 'pH', fac_water: 'Water', fac_texture: 'Texture',
    'class_Highly Suitable': 'Highly suitable', class_Suitable: 'Suitable', 'class_Moderately Suitable': 'Moderately suitable', 'class_Low Suitability': 'Low suitability', class_Unsuitable: 'Unsuitable',

    // yield
    yieldNotTrained: 'The yield model has not been trained yet, so predictions are switched off rather than guessed.',
    field: 'Field', crop: 'Crop', areaHa: 'Area (ha)', harvestYear: 'Harvest year', harvestHint: 'Default: next season',
    soilEceShort: 'Soil ECe (dS/m)', salinityAdj: 'Optional salinity adjustment',
    expectedYield: 'Expected yield', rangeTha: '{p}% range {a}–{b} t/ha', expectedProd: 'Expected production', rangeProd: 'range {a}–{b} t on {ha} ha',
    regionLabel: 'Region: {r}', national: 'national {v} t/ha', salinityX: 'salinity × {v}',
    drivers: 'What drives this estimate',
    heldOut: 'Held-out test: MAE {mae} t/ha{base}, R² {r2} ({n} seasons).', vsBaseline: ' vs {v} for last year’s yield',
    crop_wheat: 'Wheat', crop_barley: 'Barley', crop_date_palm: 'Date palm', crop_tomato: 'Tomato', crop_potato: 'Potato', crop_onion: 'Onion',

    // water
    cropSeason: 'Crop and season', plantingDate: 'Planting date',
    waterIntro: 'Future seasons use a typical year built from the last 10 years of NASA POWER weather. Past seasons use the observed weather.',
    seasonalEtc: 'Seasonal crop ET', et0: 'ET0 {v} mm', netIrr: 'Net irrigation', afterRain: 'after {v} mm effective rain',
    grossIrr: 'Gross irrigation', efficiency: 'efficiency {v}%', wholeField: 'Whole field', peak: 'peak {v} mm/day',
    dailyUse: 'Daily water use · {c}', mmDay: 'mm/day', etcSeries: 'Crop ET (ETc)', et0Series: 'Reference ET0',
    cropsLoadError: 'Could not load the crop list.',

    // map
    legend: 'Legend', farm: 'Farm', kindAnalysis: '{k}', addFarm: 'Add a farm', clickToPlace: 'Click the map to place it', name: 'Name',

    // reports
    savedAnalyses: 'Saved analyses', savedHint: 'Download one as PDF, or tick several and export them together to Excel. Reports come in the language the app is shown in.',
    regionsOverview: 'Saudi regions overview', regionsOverviewHint: 'Maps of all 13 regions with elevation, topsoil and regional wheat, barley and date palm yields.', downloadPdf: 'Download PDF',
    exportExcel: 'Export {n} to Excel', noAnalysesHint: 'No analyses yet. Run one from the menu and it will appear here.',
    title: 'Title', type: 'Type', created: 'Created', select: 'Select {v}', delete: 'Delete',

    // settings
    profile: 'Profile', memberSince: 'Member since', subscription: 'Subscription',
    subscriptionText: 'Free access during the pilot. Paid plans are not enabled yet.',
  },
  ar: {
    brand: 'تيرا ييلد 2',
    dashboard: 'لوحة التحكم', land: 'تحليل الأرض', crops: 'توصية المحاصيل', yield: 'توقع الإنتاج',
    water: 'تحليل المياه', map: 'مستكشف الخريطة', reports: 'التقارير', settings: 'الإعدادات',
    login: 'تسجيل الدخول', register: 'إنشاء حساب', logout: 'تسجيل الخروج', email: 'البريد الإلكتروني', password: 'كلمة المرور', fullName: 'الاسم الكامل',
    run: 'تشغيل التحليل', running: 'جارٍ العمل…', save: 'حفظ', latitude: 'خط العرض', longitude: 'خط الطول',
    pickOnMap: 'انقر على الخريطة لاختيار الموقع', disclaimer: 'التقديرات أداة مساعدة للقرار وتحمل قدراً من عدم اليقين، وليست تقييماً معتمداً.',
    heroTitle: 'ذكاء زراعي للأراضي السعودية',
    heroText: 'قيّم ملاءمة الأرض، ورتّب المحاصيل، وقدّر الإنتاج، وخطط لمياه الري باستخدام بيانات الأقمار الصناعية والطقس والإحصاءات الزراعية المفتوحة. يغطي مناطق المملكة الثلاث عشرة.',
    getStarted: 'ابدأ الآن', language: 'اللغة',
    loading: 'جارٍ التحميل…', retry: 'حاول مرة أخرى', optional: 'اختياري', openMenu: 'فتح القائمة', closeMenu: 'إغلاق القائمة',
    coverage: 'التغطية:', allRegions: 'مناطق المملكة الثلاث عشرة',
    genericError: 'حدث خطأ ما', networkError: 'تعذر الاتصال بالخادم. تحقق من الاتصال وحاول مرة أخرى.',
    outsideSaudi: 'النقطة خارج المملكة العربية السعودية. اختر موقعاً داخل المملكة.',
    apiTextNote: 'ملاحظات النموذج باللغة الإنجليزية.',

    landingKicker: 'المملكة العربية السعودية · 13 منطقة', howItWorks: 'كيف يعمل', fiveQuestions: 'خمسة أسئلة يجيب عنها',
    q1: 'هل هذه الأرض صالحة للزراعة؟', q2: 'ما المحاصيل الأنسب لها؟', q3: 'كم يمكن أن تنتج؟', q4: 'كم يحتاج المحصول من الماء؟', q5: 'ما الذي قد يحد من الإنتاج؟',
    whatsIn: 'ماذا تقدم المنصة',
    f1t: 'تحليل الأرض', f1: 'نسب الغطاء النباتي والمياه والعمران والأرض الجرداء من صور Sentinel-2 حول أي نقطة في المناطق الثلاث عشرة، مع طبقة على الخريطة.',
    f2t: 'توصية المحاصيل', f2: 'ترتيب 11 محصولاً، من القمح والتمور إلى الذرة الرفيعة والعنب والزيتون والحمضيات، حسب الملوحة والحرارة ودرجة الحموضة والقوام والمياه، مع مراعاة تربة كل منطقة وارتفاعها.',
    f3t: 'توقع الإنتاج', f3: 'توقع إنتاجية الموسم مع نطاق عدم اليقين، مدرّب على بيانات الفاو والإحصاءات الإقليمية السعودية.',
    f4t: 'الاحتياج المائي', f4: 'استهلاك المحصول للماء بطريقة بنمان-مونتيث (FAO-56)، يومياً وموسمياً، بالمليمتر وبالمتر المكعب للهكتار.',
    f5t: 'التقارير', f5: 'نزّل أي تحليل بصيغة PDF، أو عدة تحليلات معاً في ملف Excel.',
    s1t: 'اختر الموقع', s1: 'اختر المنطقة، أو انقر على أرضك في خريطة الأقمار الصناعية، أو اكتب إحداثياتها.',
    s2t: 'أضف ما تعرفه', s2: 'نتائج تحليل التربة، والمياه المتاحة، وطريقة الري.',
    s3t: 'احصل على إجابات بنطاقات', s3: 'الملاءمة والاحتياج المائي والإنتاج، مع عرض الافتراضات والحدود لكل منها.',
    openData: 'مبنية على بيانات مفتوحة: طقس NASA POWER، وإحصاءات الإنتاج من الفاو والهيئة العامة للإحصاء، وخرائط تربة SoilGrids، ونموذج الارتفاع Copernicus DEM، وصور Sentinel-2، مع طرق FAO-56 للمياه. النتائج تقديرات بنطاق عدم يقين معلن، تساعد في القرار إلى جانب تحاليل التربة والخبرة المحلية.',

    role: 'الدور', farmer: 'مزارع', consultant: 'مستشار', researcher: 'باحث', min8: '8 أحرف على الأقل',
    noAccount: 'ليس لديك حساب؟', haveAccount: 'لديك حساب بالفعل؟',

    region: 'المنطقة', chooseRegion: 'اختر منطقة…', nearestRegion: 'الأقرب إلى النقطة على الخريطة',
    zone_central: 'الوسطى', zone_east: 'الشرقية', zone_west: 'الغربية', zone_north: 'الشمالية', zone_south: 'الجنوبية',
    regionsHint: 'المناطق الثلاث عشرة: الوسطى والشرقية والغربية والشمالية والجنوبية.',

    yieldUntrained: 'لم يُدرَّب نموذج الإنتاج على بيانات حقيقية بعد، لذا توقع الإنتاج غير متاح. تحليلات المياه والمحاصيل والأرض تعمل الآن.',
    registeredFarms: 'المزارع المسجلة', haTotal: '{n} هكتار إجمالاً', analysesRun: 'التحليلات المنفذة', yieldLand: '{y} إنتاج · {l} أرض',
    avgTopSuit: 'متوسط أعلى ملاءمة', nRecs: '{n} توصيات', avgGross: 'متوسط الري الإجمالي', nWater: '{n} تقديرات مياه',
    yourLocations: 'مواقعك', mostRecommended: 'المحاصيل الأكثر توصية', runARec: 'شغّل توصية محاصيل لترى النتائج هنا.',
    recentAnalyses: 'أحدث التحليلات', noAnalyses: 'لا توجد تحليلات بعد.',
    kind_recommendation: 'توصية المحاصيل', kind_water: 'الاحتياج المائي', kind_yield: 'توقع الإنتاج', kind_land: 'تحليل الأرض',

    locWindow: 'الموقع وفترة الصور',
    landRegionHint: 'المناطق الثلاث عشرة: الوسطى والشرقية والغربية والشمالية والجنوبية. اختيار منطقة ينقل الخريطة إلى منطقة زراعية فيها؛ انقر على الخريطة لتحديد النقطة بدقة.',
    from: 'من', to: 'إلى', maxCloud: 'أقصى نسبة غيوم %', readingS2: 'جارٍ قراءة Sentinel-2…',
    landIntro: 'يحلل نافذة 2 كم × 2 كم من صور Sentinel-2 (بكسل 10 م) حول النقطة، باستخدام أصفى صورة في الفترة المحددة.',
    meanNdvi: 'متوسط NDVI', p90: 'المئين 90: {v}', vegCover: 'الغطاء النباتي', clearPixels: '{v}% بكسلات صافية',
    landCoverIn: 'الغطاء الأرضي · {r}', landCoverWindow: 'الغطاء الأرضي في النافذة', cloudPct: '{v}% غيوم',
    ndviNote: 'يبيّن NDVI وجود الغطاء النباتي، لا الإنتاج.',
    cls_water: 'مياه', cls_dense_vegetation: 'نباتات كثيفة', cls_sparse_vegetation: 'نباتات متفرقة', cls_built_up: 'عمران', cls_bare: 'أرض جرداء',

    siteSoil: 'الموقع والتربة',
    cropsRegionHint: 'المناطق الثلاث عشرة. اختيار منطقة ينقل الخريطة إلى منطقة زراعية فيها ويملأ خصائص تربتها السطحية المعتادة؛ استبدلها بنتائج مختبرك.',
    elevationM: 'الارتفاع {v} م', topsoil: 'التربة السطحية: \u2066pH {ph}\u2069، رمل {sand}% / طمي {silt}% / طين {clay}% (SoilGrids)', noSoil: 'لا توجد بيانات تربة للمنطقة، قيم افتراضية عامة',
    salinityNoMap: 'لا توجد خريطة إقليمية للملوحة: استخدم قيمة ECe من المختبر.',
    salinityMap: 'الملوحة من الخريطة العالمية للملوحة: نحو {v} dS/m (تقدير تقريبي بدقة 70% تقريباً). استخدم قيمة ECe من المختبر إن توفرت.',
    soilPh: 'درجة حموضة التربة pH', soilEce: 'ملوحة التربة ECe (dS/m)', soilTexture: 'قوام التربة', irrigation: 'طريقة الري',
    waterAvail: 'المياه المتاحة (م³/هكتار/موسم)', seasonTemp: 'متوسط حرارة الموسم (°م)', seasonTempHint: 'اختياري: الافتراضي من NASA POWER',
    cropsIntro: 'اختر منطقة أو انقر على حقلك في الخريطة، ثم أدخل نتائج تحليل التربة. الملوحة ودرجة الحموضة هما الأهم. يُقيَّم كل محصول في كل شهر يمكن زراعته فيه، ويُعرض أفضل شهر.',
    suitByCrop: 'الملاءمة حسب المحصول', climate: 'المناخ: {v}', score: 'الدرجة',
    plantingLine: 'الزراعة {date} · متوسط الموسم {temp} °م · الاحتياج المائي {water} م³/هكتار',
    tex_sand: 'رملية', tex_loamy_sand: 'رملية طميية', tex_sandy_loam: 'طميية رملية', tex_loam: 'طميية', tex_clay_loam: 'طميية طينية', tex_clay: 'طينية',
    irr_center_pivot: 'رش محوري', irr_drip: 'تنقيط', irr_sprinkler: 'رش', irr_surface: 'سطحي / غمر',
    fac_salinity: 'الملوحة', fac_temperature: 'الحرارة', fac_ph: 'الحموضة', fac_water: 'المياه', fac_texture: 'القوام',
    'class_Highly Suitable': 'ملائم جداً', class_Suitable: 'ملائم', 'class_Moderately Suitable': 'ملائم بدرجة متوسطة', 'class_Low Suitability': 'ملاءمة منخفضة', class_Unsuitable: 'غير ملائم',

    yieldNotTrained: 'لم يُدرَّب نموذج الإنتاج بعد، لذا أُوقفت التوقعات بدلاً من التخمين.',
    field: 'الحقل', crop: 'المحصول', areaHa: 'المساحة (هكتار)', harvestYear: 'سنة الحصاد', harvestHint: 'الافتراضي: الموسم القادم',
    soilEceShort: 'ملوحة التربة ECe (dS/m)', salinityAdj: 'تعديل اختياري للملوحة',
    expectedYield: 'الإنتاجية المتوقعة', rangeTha: 'نطاق {p}%: \u2066{a}–{b}\u2069 طن/هكتار', expectedProd: 'الإنتاج المتوقع', rangeProd: 'النطاق \u2066{a}–{b}\u2069 طن على {ha} هكتار',
    regionLabel: 'المنطقة: {r}', national: 'المعدل الوطني {v} طن/هكتار', salinityX: 'الملوحة × {v}',
    drivers: 'ما الذي يحدد هذا التقدير',
    heldOut: 'اختبار على بيانات مستبعدة: متوسط الخطأ المطلق {mae} طن/هكتار{base}، \u2066R² {r2}\u2069 ({n} موسماً).', vsBaseline: ' مقابل {v} لإنتاجية العام السابق',
    crop_wheat: 'القمح', crop_barley: 'الشعير', crop_date_palm: 'نخيل التمر', crop_tomato: 'الطماطم', crop_potato: 'البطاطس', crop_onion: 'البصل',

    cropSeason: 'المحصول والموسم', plantingDate: 'تاريخ الزراعة',
    waterIntro: 'المواسم المستقبلية تستخدم سنة نموذجية مبنية على آخر 10 سنوات من طقس NASA POWER. المواسم السابقة تستخدم الطقس المرصود.',
    seasonalEtc: 'التبخر-النتح الموسمي للمحصول', et0: 'ET0 {v} مم', netIrr: 'صافي الري', afterRain: 'بعد {v} مم من المطر الفعال',
    grossIrr: 'الري الإجمالي', efficiency: 'الكفاءة {v}%', wholeField: 'الحقل كاملاً', peak: 'الذروة {v} مم/يوم',
    dailyUse: 'الاستهلاك المائي اليومي · {c}', mmDay: 'مم/يوم', etcSeries: 'تبخر-نتح المحصول (ETc)', et0Series: 'التبخر-النتح المرجعي ET0',
    cropsLoadError: 'تعذر تحميل قائمة المحاصيل.',

    legend: 'مفتاح الخريطة', farm: 'مزرعة', kindAnalysis: '{k}', addFarm: 'إضافة مزرعة', clickToPlace: 'انقر على الخريطة لتحديد موقعها', name: 'الاسم',

    savedAnalyses: 'التحليلات المحفوظة', savedHint: 'نزّل أي تحليل بصيغة PDF، أو حدد عدة تحليلات وصدّرها معاً إلى Excel. تصدر التقارير بلغة التطبيق الحالية.',
    regionsOverview: 'نظرة عامة على مناطق المملكة', regionsOverviewHint: 'خرائط المناطق الثلاث عشرة مع الارتفاع والتربة السطحية وإنتاجية القمح والشعير والنخيل في كل منطقة.', downloadPdf: 'تنزيل PDF',
    exportExcel: 'تصدير {n} إلى Excel', noAnalysesHint: 'لا توجد تحليلات بعد. شغّل تحليلاً من القائمة وسيظهر هنا.',
    title: 'العنوان', type: 'النوع', created: 'تاريخ الإنشاء', select: 'تحديد {v}', delete: 'حذف',

    profile: 'الملف الشخصي', memberSince: 'عضو منذ', subscription: 'الاشتراك',
    subscriptionText: 'وصول مجاني خلال المرحلة التجريبية. الخطط المدفوعة غير مفعّلة بعد.',
  },
}
