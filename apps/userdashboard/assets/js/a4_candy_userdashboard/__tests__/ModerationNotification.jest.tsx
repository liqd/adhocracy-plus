import React from 'react'
import { render, fireEvent, screen, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { ModerationNotification } from '../ModerationNotification'

/** MOCK DEFINITIONS START **/

const mockedNotification = {
  pk: 2,
  item_type: 'comment' as const,
  label: 'Comment',
  text: 'example comment text',
  title: null,
  url: '/liqd-orga/ideas/2022-00001/?comment=2',
  moderate_url: '',
  api_url: '/api/userdashboard/moderation/1/comments/2/',
  feedback_api_url: '/api/comments/2/moderatorfeedback/',
  is_blocked: false,
  is_moderator_marked: false,
  is_modified: true,
  is_unread: true,
  last_edit: '5. Dezember 2022, 15:38',
  moderator_feedback: null,
  num_reports: 1,
  user_image: '/static/images/avatar-02.svg',
  user_name: 'user',
  user_profile_url: '/profile/user/'
}

const mockedIdea = {
  pk: 5,
  item_type: 'idea' as const,
  label: 'Idea',
  text: 'example idea description',
  title: 'My idea title',
  url: '/liqd-orga/ideas/2022-00005/',
  moderate_url: '/liqd-orga/ideas/2022-00005/moderate/',
  api_url: '',
  feedback_api_url: '',
  is_blocked: false,
  is_moderator_marked: false,
  is_modified: false,
  is_unread: false,
  last_edit: '5. Dezember 2022, 15:38',
  moderator_feedback: null,
  num_reports: 0,
  user_name: 'user',
  user_profile_url: '/profile/user/'
}

/** MOCK DEFINITIONS END **/

test('renders an idea with label and inline feedback button', () => {
  const tree = render(
    <ModerationNotification
      notification={mockedIdea}
      getUrlParams={() => ''}
    />
  )
  expect(screen.getByText(/example idea description/)).toBeTruthy()
  expect(screen.getByText('Idea')).toBeTruthy()
  const button = tree.container.querySelector(
    '#moderation-notification-idea-5-reply'
  )!
  expect(button).toBeTruthy()
  expect(button.getAttribute('href')).toBeNull()
  expect(button.textContent).toMatch(/Give feedback/i)
  expect(
    tree.container.querySelector('#moderation-notification-idea-5-block')
  ).toBeNull()
})

test('shows the feedback form when adding feedback to an idea', () => {
  const tree = render(
    <ModerationNotification
      notification={mockedIdea}
      getUrlParams={() => ''}
    />
  )
  fireEvent.click(
    tree.container.querySelector(
      '#moderation-notification-idea-5-reply'
    )!
  )
  expect(screen.getByLabelText('Status')).toBeTruthy()
  expect(screen.getByLabelText('Feedback')).toBeTruthy()
})

test('shows report marker for a reported idea', () => {
  const tree = render(
    <ModerationNotification
      notification={{ ...mockedIdea, num_reports: 1 }}
      getUrlParams={() => ''}
    />
  )
  expect(tree.container.querySelector('.fa-exclamation-circle')).toBeTruthy()
})

test('hides report marker for an unreported idea', () => {
  const tree = render(
    <ModerationNotification
      notification={mockedIdea}
      getUrlParams={() => ''}
    />
  )
  expect(tree.container.querySelector('.fa-exclamation-circle')).toBeNull()
})

test('shows the notification menu for an idea', () => {
  const tree = render(
    <ModerationNotification
      notification={mockedIdea}
      getUrlParams={() => ''}
    />
  )
  expect(tree.container.querySelector('.dropdown-toggle')).toBeTruthy()
  expect(screen.getByText('Mark as unread')).toBeTruthy()
})

test('shows status badge and official feedback for an idea', () => {
  render(
    <ModerationNotification
      notification={{
        ...mockedIdea,
        moderator_status: 'ACCEPTED',
        moderator_status_display: 'Accepted',
        moderator_feedback: {
          pk: 3,
          feedback_text: 'Great idea',
          last_edit: '5. Dezember 2022, 15:38'
        }
      }}
      getUrlParams={() => ''}
    />
  )
  expect(screen.getByText('Accepted')).toBeTruthy()
  expect(screen.getByText('Great idea')).toBeTruthy()
})

test('renders idea text with formatting and truncates long texts', () => {
  const tree = render(
    <ModerationNotification
      notification={{
        ...mockedIdea,
        text: '<p>A <strong>bold</strong> idea description</p>',
        text_preview: '<p>A <strong>bold</strong>…</p>'
      }}
      getUrlParams={() => ''}
    />
  )
  const text = tree.container.querySelector('.userdashboard-mod-item__text')!
  expect(text.innerHTML).toContain('<strong>bold</strong>')
  expect(text.textContent).toContain('…')
  fireEvent.click(screen.getByText('Read more'))
  expect(text.textContent).not.toContain('…')
  fireEvent.click(screen.getByText('Show less'))
  expect(text.textContent).toContain('…')
})

test('opens the idea image in a dialog', () => {
  const showModal = jest.fn()
  const originalShowModal = typeof HTMLDialogElement !== 'undefined'
    ? HTMLDialogElement.prototype.showModal
    : undefined
  if (typeof HTMLDialogElement !== 'undefined') {
    HTMLDialogElement.prototype.showModal = showModal
  }

  const tree = render(
    <ModerationNotification
      notification={{
        ...mockedIdea,
        image: {
          thumbnail: '/media/idea-thumb.jpg',
          full: '/media/idea-full.jpg'
        }
      }}
      getUrlParams={() => ''}
    />
  )

  const thumbnail = tree.container.querySelector('.userdashboard-mod-item__image')!
  expect(thumbnail.getAttribute('src')).toBe('/media/idea-thumb.jpg')
  expect(tree.container.querySelector('dialog img')).toBeNull()
  const imageButton = tree.container.querySelector('.userdashboard-mod-item__image-btn')!
  expect(imageButton.getAttribute('aria-label')).toBe('Image preview: My idea title')
  fireEvent.click(imageButton)
  expect(showModal).toHaveBeenCalled()
  expect(tree.container.querySelector('dialog img')?.getAttribute('src')).toBe('/media/idea-full.jpg')

  if (typeof HTMLDialogElement !== 'undefined') {
    HTMLDialogElement.prototype.showModal = originalShowModal!
  }
})

test('keeps a direct link to the item when a project link is available', () => {
  const tree = render(
    <ModerationNotification
      notification={mockedIdea}
      getUrlParams={() => ''}
      projectTitle="Test Project"
      projectUrl="/project/test/"
    />
  )

  expect(tree.container.querySelector('a[href="/project/test/"]')).toBeTruthy()
  expect(tree.container.querySelector('a[href="/liqd-orga/ideas/2022-00005/"]')).toBeTruthy()
})

test('Render <ModerationNotification>', () => {
  render(
    <ModerationNotification
      notification={mockedNotification}
      getUrlParams={() => ''}
    />
  )
  const comment = screen.getByText(/example comment/)
  expect(comment).toBeTruthy()
})

test('showing "mark as read" alert', async () => {
  const mockedFn = jest.fn()
  const tree = render(
    <ModerationNotification
      notification={mockedNotification}
      getUrlParams={() => ''}
      loadData={mockedFn}
    />
  )
  const readButton = tree.container.querySelector('.dropdown-item')!
  fireEvent.click(readButton)
  await waitFor(() => {
    const foundAlert = screen.getByText(/mock alert/)
    expect(foundAlert).toBeTruthy()
  })
})

test('showing blocked alert', async () => {
  const mockedFn = jest.fn()
  const tree = render(
    <ModerationNotification
      notification={{ ...mockedNotification, is_moderator_marked: true }}
      getUrlParams={() => ''}
      loadData={mockedFn}
    />
  )
  const blockButton = tree.container.querySelector(
    '#moderation-notification-comment-2-block'
  )!
  fireEvent.click(blockButton)
  await waitFor(() => {
    const foundAlert = screen.getByText(/mock alert/)
    expect(foundAlert).toBeTruthy()
  })
})

test('showing highlighted alert', async () => {
  const mockedFn = jest.fn()
  const tree = render(
    <ModerationNotification
      notification={mockedNotification}
      getUrlParams={() => ''}
      loadData={mockedFn}
    />
  )
  const highlightButton = tree.container.querySelector(
    '#moderation-notification-comment-2-highlight'
  )!
  fireEvent.click(highlightButton)
  await waitFor(() => {
    const foundAlert = screen.getByText(/mock alert/)
    expect(foundAlert).toBeTruthy()
  })
})
