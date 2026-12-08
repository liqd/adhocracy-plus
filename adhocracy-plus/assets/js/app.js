import { Dropdown } from 'bootstrap'
import 'django'
import 'select2' // used to skin select element used in livequestions
import 'slick-carousel' // for project tile carousel and polls

import '../../../apps/actions/assets/timestamps.js'
import '../../../apps/dashboard/assets/ajax_modal.js'
import '../../../apps/maps/assets/map-address.js'
import '../../../apps/moderatorremark/assets/idea_remarks.js'
import '../../../apps/newsletters/assets/dynamic_fields.js'
import '../../../apps/mapideas/assets/js/map_list_view.js'
import '../../../apps/contrib/assets/js/list_accordion_scroll.js'
import '../../../apps/notifications/assets/js/notifications.js'
import '../../../apps/users/assets/js/auth_modal.js'

// expose react components
import {
  commentsAsync as ReactCommentsAsync,
  follows as ReactFollows,
  ratings as ReactRatings,
  reports as ReactReports,
  widget as ReactWidget
} from 'adhocracy4'

import { renderLanguageChoice } from '../../../apps/organisations/assets/react_language_choice.tsx'
import { renderProjectDetailFollow } from '../../../apps/projects/assets/js/project_detail_follow.tsx'
import { initGuestProjectAlerts } from '../../../apps/projects/assets/js/guest_project_alert.js'
import { initPhaseProgress } from '../../../apps/projects/assets/js/phase_progress.js'
import { initProjectDetailParticipationView } from '../../../apps/projects/assets/js/project_detail_participation_view.js'

function initHeaderScroll () {
  const header = document.querySelector('.header-upper')
  if (!header) {
    return
  }

  const hideThreshold = header.offsetHeight
  let lastScrollY = window.scrollY
  let ticking = false

  function update () {
    const scrollY = window.scrollY

    if (scrollY <= 0) {
      // Always visible at the very top of the page.
      header.classList.remove('header-upper--hidden')
    } else if (scrollY > lastScrollY && scrollY > hideThreshold) {
      // Scrolling down past the threshold hides the header.
      header.classList.add('header-upper--hidden')
    } else if (scrollY < lastScrollY) {
      // Any upward scroll reveals the header again, immediately.
      header.classList.remove('header-upper--hidden')
    }

    lastScrollY = scrollY
    ticking = false
  }

  window.addEventListener('scroll', function () {
    if (!ticking) {
      window.requestAnimationFrame(update)
      ticking = true
    }
  }, { passive: true })
}

function init () {
  ReactWidget.initialise('a4', 'comment_async', ReactCommentsAsync.renderComment)
  ReactWidget.initialise('a4', 'follows', ReactFollows.renderFollow)
  ReactWidget.initialise('a4', 'project-detail-follow', renderProjectDetailFollow)
  ReactWidget.initialise('a4', 'ratings', ReactRatings.renderRatings)
  ReactWidget.initialise('a4', 'reports', ReactReports.renderReports)

  ReactWidget.initialise('euth', 'language-choice', renderLanguageChoice)

  initProjectDetailParticipationView()
  initGuestProjectAlerts()
  initPhaseProgress()
  initHeaderScroll()

  $('.project-tile-carousel').slick({
    initialSlide: 0,
    focusOnSelect: false,
    centerMode: false,
    dots: false,
    arrows: false,
    centerPadding: 30,
    mobileFirst: true,
    infinite: false,
    variableWidth: false,
    slidesToShow: 1.2,
    responsive: [
      {
        breakpoint: 1024,
        settings: {
          slidesToShow: 3,
          arrows: true
        }
      }
    ]
  })

  if ($.fn.select2) {
    $('.js-select2').select2()
  }
}

document.addEventListener('DOMContentLoaded', init, false)
document.addEventListener('DOMContentLoaded', function () {
  document.querySelectorAll('.userindicator__dropdown-close').forEach(function (btn) {
    btn.addEventListener('click', function () {
      const root = btn.closest('.userindicator__dropdown')
      if (!root) {
        return
      }
      const toggle = root.querySelector('.dropdown-toggle.show')
      if (toggle) {
        Dropdown.getOrCreateInstance(toggle).hide()
      }
    })
  })
})
function initPasswordToggles (root) {
  const scope = root || document
  // Add toggle buttons to password fields
  scope.querySelectorAll('.password-toggle').forEach(function (passwordField) {
    // Skip fields that already have a toggle (e.g. after an htmx swap)
    if (passwordField.dataset.passwordToggleInitialized) {
      return
    }
    passwordField.dataset.passwordToggleInitialized = 'true'

    // Create wrapper
    const wrapper = document.createElement('div')
    wrapper.className = 'password-field-wrapper'

    // Wrap the password field
    passwordField.parentNode.insertBefore(wrapper, passwordField)
    wrapper.appendChild(passwordField)

    // Create toggle button
    const toggleBtn = document.createElement('button')
    toggleBtn.type = 'button'
    toggleBtn.className = 'password-toggle-btn'
    toggleBtn.innerHTML = '<i class="fas fa-eye"></i>'
    toggleBtn.setAttribute('aria-label', 'Show password')

    // Add toggle functionality
    toggleBtn.addEventListener('click', function () {
      const type = passwordField.getAttribute('type') === 'password' ? 'text' : 'password'
      passwordField.setAttribute('type', type)

      // Update button icon and aria-label
      if (type === 'text') {
        this.innerHTML = '<i class="fas fa-eye-slash"></i>'
        this.setAttribute('aria-label', 'Hide password')
      } else {
        this.innerHTML = '<i class="fas fa-eye"></i>'
        this.setAttribute('aria-label', 'Show password')
      }
    })

    wrapper.appendChild(toggleBtn)
  })
}

document.addEventListener('DOMContentLoaded', function () {
  initPasswordToggles()
})
document.addEventListener('htmx:afterSwap', function (event) {
  initPasswordToggles(event.detail.target)
})
export function getCurrentPath () {
  return location.pathname
}
