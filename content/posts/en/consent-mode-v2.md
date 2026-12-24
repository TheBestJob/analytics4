---
title: 'Google Consent Mode V2: mandatory guide for GDPR, GTM and GA4 compliance'
description: 'Consent Mode V2 guide: ad_user_data, ad_personalization, ad_storage
  and analytics_storage, Basic vs Advanced mode, and GTM implementation.'
date: '2026-01-01'
image: /analytics4/assets/blog/6d40e9f74e22ea3c5ec2.png
published: true
translation_key: consent-mode-v2
seo_title: 'Google Consent Mode V2: mandatory guide for GDPR, GTM and GA4 compliance'
---

If you manage a website or advertising campaigns in Europe (EEA/EU), implementing Google Consent Mode V2 is a fundamental requirement for legal compliance and for effective digital marketing. This updated version is essential to keep using Google services such as [Google Ads](https://analytics4.online/en/google-ads/) (including remarketing and bidding) and Google Analytics 4 (GA4), especially under GDPR and ePrivacy rules.

This guide gives direct answers on the technical requirements and the implications for your data strategy.

## The mandatory updates: the 4 key Consent Mode V2 parameters

Consent Mode V2 strengthens consent management with two new parameters, added to the two that already existed. A correct Consent Management Platform (CMP) implementation must send Google these four consent states:

### **The new mandatory parameters (March 2024)**

These two parameters control consent signals for personal data used in advertising:

* ad_user_data: controls whether the user’s personal data can be sent to Google for advertising. Consent is required, for example, for Enhanced Conversions.
  * Possible states: granted or denied.
* ad_personalization: controls whether user data can be used for personalised advertising (remarketing, audience segmentation).
  * Possible states: granted or denied.

### **The existing parameters**

These parameters manage storage of information (such as cookies) for analytics and advertising:

* ad_storage: enables storage (for example via cookies) for advertising purposes.
* analytics_storage: enables storage for analytics purposes (for example visit duration in GA4).

## Basic vs Advanced Consent Mode: the difference for your data

Google Consent Mode V2 can be implemented in two main modes, with a direct impact on measurement and modelling:

![](/analytics4/assets/blog/d61990c7479c9d64c28d.png)

Google strongly recommends Advanced Mode to maximise compliant data collection, because it enables conversion modelling.

### **How data modelling works**

When a user denies consent, the cookieless ping sent to Google does not contain personal identifiers such as GCLID. Google’s systems use those anonymous signals with historical data and data from consenting users to estimate the behaviour and conversions of users who refused tracking.

This process:

* Improves the accuracy of GA4 reporting.
* Keeps automated bidding in Google Ads (Smart Bidding) effective.

## Technical implementation with Google Tag Manager (GTM)

Consent Mode V2 needs a Google-certified CMP (recommended) or a manual setup with Google Tag Manager (GTM) and a data layer.

* Consent initialisation (default state): on page load, set the default consent state to denied for all parameters (ad_storage, analytics_storage, ad_user_data, ad_personalization) for EEA/EU users.
* Consent update: after the user interacts with the banner, the CMP must send an update command to GTM with the new granted or denied states for each parameter.
* Tag configuration: all Google tags in GTM (GA4 Config, Google Ads Conversion, and others) must support Consent Mode and fire only when the required consent state is granted.

Make sure your CMP (Iubenda, Cookiebot, OneTrust and similar) natively supports ad_user_data and ad_personalization.

For a practical demo of Consent Mode V2 setup, see: [How to Install Consent Mode V2 (with GTM and Cookie Information) - Live Demo.](https://www.youtube.com/watch?v=bUS-kRbu-ws)
