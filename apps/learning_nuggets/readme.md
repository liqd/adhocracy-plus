# Learning Nuggets

This app introduces the **Learning Center**, a dynamic content hub for educational nuggets organized by category. It blends structured Wagtail page models, global snippet management, and dynamic frontend behavior — offering a modular, scalable way to build learning content.

---

## Features

- **Learning Center Landing Page**  
  A singleton page under the homepage that acts as the entry point to the Learning Center. It renders a category-based index and loads nugget content dynamically.

- **Category-Based Nuggets**  
  Nuggets are organized into categories (managed as **Wagtail snippets**) and rendered via custom URLs like:

  ```
  /learning-center/<category>/<nugget>/
  ```

- **htmx-Powered Navigation**  
  Nuggets load in the sidebar via [htmx](https://htmx.org/) (`hx-get` / `hx-target` / `hx-push-url`) for smooth transitions, while still supporting full server-side rendering (SSR) as a fallback. The views serve a partial when `request.htmx` is true (`django-htmx`), otherwise the full page.

- **Sidebar Search**: the help sidebar can search across page titles, nugget titles and nugget descriptions. Matching is case-insensitive and also finds partial words. Results are deduplicated per page and announced to screen readers via a live region.

- **Suggested Content**: editors can link a nugget to Wagtail pages and to platform pages (organisation, project, project dashboard, project settings, moderation dashboard, and each of the ten module types). When the sidebar is opened on a linked page, those nuggets are shown first in a highlighted block. Suggestions are hidden while searching and the nuggets stay in their regular categories.

- **Video Block Support**  
  Repurposed a `VideoBlock` from the Liquid site and added it to the CMS. It can be embedded within any nugget to enhance interactivity. For videos larger than the 20 MB upload limit, the extras block also offers a **video embed** field that accepts YouTube or Vimeo links. The embed stays inert until the user consents; the preview image is proxied through our own origin (`embed-thumbnail` view), so the browser never contacts YouTube or Vimeo before the video is played.

- **Role-Based Access**  
  Categories are grouped by an editable **Permission Level** snippet (Participant, Initiator, Moderator) instead of hardcoded choices, so labels and their order can be managed in Wagtail.

- **Nugget Metadata**
  Each nugget can have a PNG icon and an estimated reading time. Both are shown in the Learning Center start screen and the category listing.

- **Modular Asset Structure**  
  Introduced an `assets/` folder at the app level to hold JS/CSS for better modularity and maintainability.

---

## Setup Instructions

### 1. Create the “Learning Nuggets” Singleton Page

- In Wagtail admin, go to the **Homepage**
- Add a new child page using the appropriate `LearningCenterPage` model
- **Name it exactly**: `Learning Center`  
  (this is critical for URL resolution to work)

This page will become the parent for all individual nuggets.

> 💡 **Future enhancement:**  
> Improve routing so it no longer depends on the page title being `"Learning Center"`. Instead, we could fetch the first instance of the `LearningCenterPage` dynamically or use a site setting to define it explicitly. This would improve flexibility and avoid title-coupling.

---

### 2. Add Nuggets

- Under the “Learning Center” page, create new `LearningNuggetPage` entries
- Each nugget is tied to a **Category snippet**
- The category’s slug is used to build the final URL

---

### 3. Manage Categories via Snippets

- Go to **Snippets > Learning Categories**
- Add/edit categories globally
- Assign them to nuggets through the dropdown field in each nugget page

Each category has:

- A slug (used in URLs)
- An internal name (used in Wagtail to tell categories apart)
- An optional public name (shown in the Learning Center, falls back to the internal name)
- A description
- A role-based permission level (selectable **Permission Level** snippet)

The content blocks inside a nugget can have an optional section heading. If it
is left empty (or equals the page title), only the nugget title is shown, so the
title is not duplicated in the Learning Center.

### 4. Nugget Icons

The Font Awesome PNGs used by the demo content live in
`apps/learning_nuggets/static/learning_nuggets/icons/`. The
`seed_learning_nuggets` command imports them into Wagtail images and assigns
them to the demo nuggets.

For real content, upload a PNG under **Images** in Wagtail and select it in the
nugget's **Icon** field. The reading time is entered in minutes in the
**Read length** field.

> ⚠️ **The `permission_level` is not enforced yet.** All categories and nuggets
> are publicly visible regardless of the level. The permissions in `rules.py`
> (`view_participant_content`, `view_initiator_content`,
> `view_moderator_content`) are defined but not checked anywhere.
>
> Reason: the underlying `is_initiator` / `is_moderator` predicates from
> `adhocracy4` require a **project/organisation** as the subject, but
> `LearningCategory` is a global snippet with no such relation. Enforcing role
> access needs a concept first (global groups/staff, Wagtail groups, or an
> organisation FK on the category). Implementation should filter/404 at object
> level in the views.

### 5. English Translations

Wagtail i18n is enabled with **German as the primary content language** and
English as the second language. Existing content is assigned to the German
locale by a data migration; new categories and permission levels default to
German in the Wagtail admin.

- Editors translate an existing German page or snippet with the **Translate**
  action. This action is scoped to `LearningCenterPage`, `LearningNuggetPage`,
  `LearningCategory` and `PermissionLevel`. Pages are created as drafts and need
  to be published before they are served; snippets copy all fields immediately.
- The other CMS pages (homepage, simple pages, news, use cases, contact pages)
  keep their single-record **Common / English / German** edit tabs and are not
  translated in Wagtail. A Learning Center page translation can therefore be
  created under its existing German CMS parent without creating a native
  translation of that CMS parent.
- Translation copies keep the same fields and panels, including
  suggestion links. Suggested pages are matched across a page's translation
  family, so a suggestion linked to the German page also works on its English
  translation.
- If an English translation is missing or unpublished, the German original is
  shown instead. Search and suggestions only operate on the resolved language
  version, so German and English versions never appear twice.
- The help area uses the active UI language rather than language-prefixed URLs.
  The content language is marked with `lang` attributes so screen readers
  pronounce German fallback content correctly while the UI is in English.
- Translation uses the normal page and snippet edit permissions; no separate
  translation permission is required. Each translated page and destination
  parent must be editable/addable by the user, and a failed translation rolls
  back all pages created by that action.
- A category slug must be unique across all languages because German fallback
  and active-language content can appear together; a permission level name must
  be unique within its language. Translating a snippet into a language where
  its slug or name is already used shows a form error instead of saving.
- `seed_learning_nuggets` only creates and updates German demo records and
  preserves existing translations when rerun. `--reset` removes the translations
  of the German demo records together with the German demo content.

### 6. Link Nuggets to Pages

On the nugget page, open the **Suggested for pages** panel:

- **Suggested platform pages** links the nugget to platform routes (organisation,
  project, project dashboard, project settings, moderation dashboard) and to
  each participation module type individually.
- **Suggested pages** links the nugget to specific Wagtail pages.

The platform page types are seeded by a data migration and can only be renamed
or reordered. Their `key` is matched against the current URL, so it must not be
changed in code without a migration.

---

## Preview Limitations

> ⚠️ **Wagtail’s preview functionality is currently unsupported for nuggets.**

Due to the use of custom routing (e.g., via a `CategoryView`), Wagtail’s default preview URLs don’t work. It attempts to load draft content through the live view, which fails if the associated category isn’t published or the object isn't resolved.

### Possible fix (future):

- Implement a custom `serve_preview()` method on the `LearningNuggetPage` model
- This would bypass the URL resolver and render the preview using a custom template
