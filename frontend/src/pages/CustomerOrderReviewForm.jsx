import { useState } from 'react';
import { createCustomerOrderReview } from '../api.js';

const MIN_RATING = 1;
const MAX_RATING = 5;
const MAX_COMMENT_LENGTH = 1000;
const RATING_OPTIONS = Array.from(
  { length: MAX_RATING - MIN_RATING + 1 },
  (_, index) => MIN_RATING + index,
);

export function CustomerOrderReviewForm({ orderId, review, onSubmitted }) {
  const [rating, setRating] = useState(null);
  const [comment, setComment] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function submitReview(event) {
    event.preventDefault();
    if (rating === null) return;

    setBusy(true);
    setError('');
    try {
      await createCustomerOrderReview(orderId, { rating, comment });
      await onSubmitted();
    } catch (reviewError) {
      setError(reviewError.message || 'We could not save your review. Try again.');
    } finally {
      setBusy(false);
    }
  }

  if (review) {
    return (
      <section aria-label="Your review" className="customer-review-summary">
        <h3>Your review</h3>
        <p>
          <span aria-hidden="true" className="customer-review-stars">
            {'★'.repeat(review.rating)}
            {'☆'.repeat(MAX_RATING - review.rating)}
          </span>{' '}
          <strong>
            {review.rating} out of {MAX_RATING}
          </strong>
        </p>
        {review.comment ? <p>{review.comment}</p> : <p>No comment added.</p>}
      </section>
    );
  }

  return (
    <section aria-labelledby="customer-review-heading" className="customer-review-panel">
      <h3 id="customer-review-heading">How was your order?</h3>
      <form onSubmit={submitReview}>
        <fieldset className="customer-review-rating" disabled={busy}>
          <legend>Rating</legend>
          <div className="customer-review-rating-options">
            {RATING_OPTIONS.map((value) => (
              <label key={value}>
                <input
                  checked={rating === value}
                  name={`order-${orderId}-rating`}
                  onChange={() => setRating(value)}
                  type="radio"
                  value={value}
                />
                <span aria-hidden="true">{value} ★</span>
                <span className="sr-only">
                  {value} {value === 1 ? 'star' : 'stars'}
                </span>
              </label>
            ))}
          </div>
        </fieldset>
        <label className="customer-review-comment" htmlFor="customer-review-comment">
          Comment (optional)
          <textarea
            id="customer-review-comment"
            maxLength={MAX_COMMENT_LENGTH}
            onChange={(event) => setComment(event.target.value)}
            value={comment}
          />
        </label>
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        <button className="primary-button" disabled={busy || rating === null} type="submit">
          {busy ? 'Saving review...' : 'Submit review'}
        </button>
      </form>
    </section>
  );
}
