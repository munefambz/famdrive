# FamDrive

FamDrive is a family cloud app for photos, videos and files. Firebase
Email/Password handles mobile sign-in; the FamDrive API owns user profiles,
family membership, storage and file access.

## Firebase setup

The mobile apps are configured for Firebase project `famdrive-2030`. To refresh
the native and Dart configuration after changing Firebase apps:

```bash
flutterfire configure --project=famdrive-2030 --platforms=ios,android
```

Email/Password sign-in must be enabled in Firebase Authentication. The app
signs in with Firebase, then exchanges the Firebase ID token with
`POST /api/auth/firebase-session`. All FamDrive data requests use the API's
access token.

## Run

```bash
flutter pub get
flutter run
```

Set a local API URL with
`--dart-define=API_BASE_URL=http://localhost:8000` as needed.
