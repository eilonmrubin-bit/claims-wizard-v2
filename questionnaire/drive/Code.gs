/**
 * שמירת שאלון קליטה בדרייב של המשרד (Google Apps Script).
 *
 * ההתקנה (פעם אחת, בחשבון הגוגל שמחזיק את תיקיית הקליטה):
 *   1. script.google.com ← פרויקט חדש ← להדביק את הקובץ הזה.
 *   2. Project Settings ← Script properties:
 *        FOLDER_ID = מזהה תיקיית הקליטה (החלק שאחרי folders/ בקישור)
 *        TOKEN     = מחרוזת אקראית ארוכה
 *   3. Deploy ← New deployment ← Web app; Execute as: Me; Who has access: Anyone.
 *   4. את כתובת ה-Web app ואת ה-TOKEN מכניסים לקישור של השאלון:
 *        ...?drive=<כתובת>&key=<TOKEN>
 *      (לא לשמור אותם בריפו: הוא ציבורי.)
 *
 * כל שאלון נשמר כקובץ טקסט "<שם הלקוח> - שאלון קליטה.txt" בתיקיית הלקוח
 * (תיקייה קיימת ששמה מכיל את מספר הזהות או זהה לשם; אחרת נפתחת תיקייה בשם הלקוח).
 * שליחה חוזרת של אותו לקוח (העובדת משלימה) מחליפה את תוכן הקובץ.
 * האשף קורא את הקבצים מהתיקייה המסונכרנת במחשב (Google Drive for desktop).
 */
var FILE_SUFFIX = ' - שאלון קליטה.txt';

function doPost(e) {
  try {
    var props = PropertiesService.getScriptProperties();
    var body = JSON.parse(e.postData.contents);
    if (!body || body.key !== props.getProperty('TOKEN')) return reply_({ ok: false, error: 'key' });
    var text = String(body.text || '');
    if (text.indexOf('#שאלון:') < 0 || text.length > 200000) return reply_({ ok: false, error: 'content' });
    var name = clean_(body.name) || 'לקוח ללא שם';
    var id = String(body.id || '').replace(/\D/g, '');

    var root = DriveApp.getFolderById(props.getProperty('FOLDER_ID'));
    var folder = clientFolder_(root, name, id);
    var fileName = name + FILE_SUFFIX;
    var files = folder.getFilesByName(fileName);
    if (files.hasNext()) files.next().setContent(text);
    else folder.createFile(fileName, text, MimeType.PLAIN_TEXT);
    return reply_({ ok: true });
  } catch (err) {
    return reply_({ ok: false, error: 'server' });
  }
}

function clientFolder_(root, name, id) {
  var it = root.getFolders();
  var byName = null;
  while (it.hasNext()) {
    var f = it.next();
    var n = f.getName();
    if (id.length >= 5 && n.indexOf(id) >= 0) return f;
    if (!byName && n.trim() === name) byName = f;
  }
  return byName || root.createFolder(name);
}

function clean_(s) {
  return String(s || '').replace(/[\\\/:*?"<>|#\n\r\t]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 80);
}

function reply_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}
