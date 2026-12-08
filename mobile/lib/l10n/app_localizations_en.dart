// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get appTitle => 'Memora';

  @override
  String get appTagline => 'Find your things. Remember what matters.';

  @override
  String get actionSave => 'Save';

  @override
  String get actionCancel => 'Cancel';

  @override
  String get actionRetry => 'Retry';

  @override
  String get actionDelete => 'Delete';

  @override
  String get actionSearch => 'Search';

  @override
  String get actionAccept => 'Accept';

  @override
  String get actionDecline => 'Decline';

  @override
  String get actionEndLink => 'End link';

  @override
  String get actionLogIn => 'Log in';

  @override
  String get actionCreateAccount => 'Create account';

  @override
  String get actionForgotPassword => 'Forgot password';

  @override
  String get actionAdd => 'Add';

  @override
  String get noticeMedicalDisclaimer =>
      'Memora does not diagnose or treat any medical condition and gives no medical advice. It only stores and finds text and readings that were saved.';

  @override
  String get noticeAiCreated =>
      'This answer was created by an AI component. Please check the source text.';

  @override
  String get noticeAiShort => 'Made by AI. Please check the source.';

  @override
  String noticeItemLastSeen(String dateTime) {
    return 'Last seen in a photo taken on $dateTime. The item may have moved.';
  }

  @override
  String get noticeDetectedItems =>
      'Detected items may be incomplete or wrong. Please check the photo.';

  @override
  String get noticeReadingsReference =>
      'Memora stores readings for reference. It does not interpret them.';

  @override
  String get noticeNoAnswer =>
      'The saved consultation records do not contain an answer to this question.';

  @override
  String get noticeNoItemStored => 'No photo of this item has been saved.';

  @override
  String get noticeLinkRequestSent =>
      'If this email address belongs to a Patient account, the request was sent.';

  @override
  String get noticeAccessDenied =>
      'You do not have access to this information.';

  @override
  String get noticeExternalServiceConsent =>
      'Your question and the matching text from your saved records are sent to an external language service to create the answer. Do you agree?';

  @override
  String get noticeEnglishOnly => 'English only.';

  @override
  String get emptyMemories =>
      'Nothing saved yet. Add your first note, voice note or photo.';

  @override
  String get emptyResults => 'No matching memories found.';

  @override
  String get emptyReadings => 'No readings yet.';

  @override
  String get emptyReminders => 'No reminders. Add one to get a notification.';

  @override
  String get emptyLinks => 'No linked people yet.';

  @override
  String get errorOffline =>
      'No internet connection. Please connect and try again.';

  @override
  String get errorGeneric => 'Something went wrong. Please try again.';

  @override
  String get searchHint => 'Ask anything, e.g. Where are my keys?';
}
