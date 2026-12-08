import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:material_ui/material_ui.dart' show GlobalMaterialLocalizations;
import 'package:intl/intl.dart' as intl;

import 'app_localizations_en.dart';

// ignore_for_file: type=lint

/// Callers can lookup localized strings with an instance of AppLocalizations
/// returned by `AppLocalizations.of(context)`.
///
/// Applications need to include `AppLocalizations.delegate()` in their app's
/// `localizationDelegates` list, and the locales they support in the app's
/// `supportedLocales` list. For example:
///
/// ```dart
/// import 'l10n/app_localizations.dart';
///
/// return MaterialApp(
///   localizationsDelegates: AppLocalizations.localizationsDelegates,
///   supportedLocales: AppLocalizations.supportedLocales,
///   home: MyApplicationHome(),
/// );
/// ```
///
/// ## Update pubspec.yaml
///
/// Please make sure to update your pubspec.yaml to include the following
/// packages:
///
/// ```yaml
/// dependencies:
///   # Internationalization support.
///   flutter_localizations:
///     sdk: flutter
///   intl: any # Use the pinned version from flutter_localizations
///
///   # Rest of dependencies
/// ```
///
/// ## iOS Applications
///
/// iOS applications define key application metadata, including supported
/// locales, in an Info.plist file that is built into the application bundle.
/// To configure the locales supported by your app, you’ll need to edit this
/// file.
///
/// First, open your project’s ios/Runner.xcworkspace Xcode workspace file.
/// Then, in the Project Navigator, open the Info.plist file under the Runner
/// project’s Runner folder.
///
/// Next, select the Information Property List item, select Add Item from the
/// Editor menu, then select Localizations from the pop-up menu.
///
/// Select and expand the newly-created Localizations item then, for each
/// locale your application supports, add a new item and select the locale
/// you wish to add from the pop-up menu in the Value field. This list should
/// be consistent with the languages listed in the AppLocalizations.supportedLocales
/// property.
abstract class AppLocalizations {
  AppLocalizations(String locale)
    : localeName = intl.Intl.canonicalizedLocale(locale.toString());

  final String localeName;

  static AppLocalizations? of(BuildContext context) {
    return Localizations.of<AppLocalizations>(context, AppLocalizations);
  }

  static const LocalizationsDelegate<AppLocalizations> delegate =
      _AppLocalizationsDelegate();

  /// A list of this localizations delegate along with the default localizations
  /// delegates.
  ///
  /// Returns a list of localizations delegates containing this delegate along with
  /// GlobalMaterialLocalizations.delegates.
  ///
  /// Additional delegates can be added by appending to this list in
  /// MaterialApp. This list does not have to be used at all if a custom list
  /// of delegates is preferred or required.
  static const List<LocalizationsDelegate<dynamic>> localizationsDelegates =
      <LocalizationsDelegate<dynamic>>[
        delegate,
        ...GlobalMaterialLocalizations.delegates,
      ];

  /// A list of this localizations delegate's supported locales.
  static const List<Locale> supportedLocales = <Locale>[Locale('en')];

  /// No description provided for @appTitle.
  ///
  /// In en, this message translates to:
  /// **'Memora'**
  String get appTitle;

  /// No description provided for @appTagline.
  ///
  /// In en, this message translates to:
  /// **'Find your things. Remember what matters.'**
  String get appTagline;

  /// No description provided for @actionSave.
  ///
  /// In en, this message translates to:
  /// **'Save'**
  String get actionSave;

  /// No description provided for @actionCancel.
  ///
  /// In en, this message translates to:
  /// **'Cancel'**
  String get actionCancel;

  /// No description provided for @actionRetry.
  ///
  /// In en, this message translates to:
  /// **'Retry'**
  String get actionRetry;

  /// No description provided for @actionDelete.
  ///
  /// In en, this message translates to:
  /// **'Delete'**
  String get actionDelete;

  /// No description provided for @actionSearch.
  ///
  /// In en, this message translates to:
  /// **'Search'**
  String get actionSearch;

  /// No description provided for @actionAccept.
  ///
  /// In en, this message translates to:
  /// **'Accept'**
  String get actionAccept;

  /// No description provided for @actionDecline.
  ///
  /// In en, this message translates to:
  /// **'Decline'**
  String get actionDecline;

  /// No description provided for @actionEndLink.
  ///
  /// In en, this message translates to:
  /// **'End link'**
  String get actionEndLink;

  /// No description provided for @actionLogIn.
  ///
  /// In en, this message translates to:
  /// **'Log in'**
  String get actionLogIn;

  /// No description provided for @actionCreateAccount.
  ///
  /// In en, this message translates to:
  /// **'Create account'**
  String get actionCreateAccount;

  /// No description provided for @actionForgotPassword.
  ///
  /// In en, this message translates to:
  /// **'Forgot password'**
  String get actionForgotPassword;

  /// No description provided for @actionAdd.
  ///
  /// In en, this message translates to:
  /// **'Add'**
  String get actionAdd;

  /// No description provided for @noticeMedicalDisclaimer.
  ///
  /// In en, this message translates to:
  /// **'Memora does not diagnose or treat any medical condition and gives no medical advice. It only stores and finds text and readings that were saved.'**
  String get noticeMedicalDisclaimer;

  /// No description provided for @noticeAiCreated.
  ///
  /// In en, this message translates to:
  /// **'This answer was created by an AI component. Please check the source text.'**
  String get noticeAiCreated;

  /// No description provided for @noticeAiShort.
  ///
  /// In en, this message translates to:
  /// **'Made by AI. Please check the source.'**
  String get noticeAiShort;

  /// No description provided for @noticeItemLastSeen.
  ///
  /// In en, this message translates to:
  /// **'Last seen in a photo taken on {dateTime}. The item may have moved.'**
  String noticeItemLastSeen(String dateTime);

  /// No description provided for @noticeDetectedItems.
  ///
  /// In en, this message translates to:
  /// **'Detected items may be incomplete or wrong. Please check the photo.'**
  String get noticeDetectedItems;

  /// No description provided for @noticeReadingsReference.
  ///
  /// In en, this message translates to:
  /// **'Memora stores readings for reference. It does not interpret them.'**
  String get noticeReadingsReference;

  /// No description provided for @noticeNoAnswer.
  ///
  /// In en, this message translates to:
  /// **'The saved consultation records do not contain an answer to this question.'**
  String get noticeNoAnswer;

  /// No description provided for @noticeNoItemStored.
  ///
  /// In en, this message translates to:
  /// **'No photo of this item has been saved.'**
  String get noticeNoItemStored;

  /// No description provided for @noticeLinkRequestSent.
  ///
  /// In en, this message translates to:
  /// **'If this email address belongs to a Patient account, the request was sent.'**
  String get noticeLinkRequestSent;

  /// No description provided for @noticeAccessDenied.
  ///
  /// In en, this message translates to:
  /// **'You do not have access to this information.'**
  String get noticeAccessDenied;

  /// No description provided for @noticeExternalServiceConsent.
  ///
  /// In en, this message translates to:
  /// **'Your question and the matching text from your saved records are sent to an external language service to create the answer. Do you agree?'**
  String get noticeExternalServiceConsent;

  /// No description provided for @noticeEnglishOnly.
  ///
  /// In en, this message translates to:
  /// **'English only.'**
  String get noticeEnglishOnly;

  /// No description provided for @emptyMemories.
  ///
  /// In en, this message translates to:
  /// **'Nothing saved yet. Add your first note, voice note or photo.'**
  String get emptyMemories;

  /// No description provided for @emptyResults.
  ///
  /// In en, this message translates to:
  /// **'No matching memories found.'**
  String get emptyResults;

  /// No description provided for @emptyReadings.
  ///
  /// In en, this message translates to:
  /// **'No readings yet.'**
  String get emptyReadings;

  /// No description provided for @emptyReminders.
  ///
  /// In en, this message translates to:
  /// **'No reminders. Add one to get a notification.'**
  String get emptyReminders;

  /// No description provided for @emptyLinks.
  ///
  /// In en, this message translates to:
  /// **'No linked people yet.'**
  String get emptyLinks;

  /// No description provided for @errorOffline.
  ///
  /// In en, this message translates to:
  /// **'No internet connection. Please connect and try again.'**
  String get errorOffline;

  /// No description provided for @errorGeneric.
  ///
  /// In en, this message translates to:
  /// **'Something went wrong. Please try again.'**
  String get errorGeneric;

  /// No description provided for @searchHint.
  ///
  /// In en, this message translates to:
  /// **'Ask anything, e.g. Where are my keys?'**
  String get searchHint;
}

class _AppLocalizationsDelegate
    extends LocalizationsDelegate<AppLocalizations> {
  const _AppLocalizationsDelegate();

  @override
  Future<AppLocalizations> load(Locale locale) {
    return SynchronousFuture<AppLocalizations>(lookupAppLocalizations(locale));
  }

  @override
  bool isSupported(Locale locale) =>
      <String>['en'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'en':
      return AppLocalizationsEn();
  }

  throw FlutterError(
    'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
    'an issue with the localizations generation tool. Please file an issue '
    'on GitHub with a reproducible sample app and the gen-l10n configuration '
    'that was used.',
  );
}
