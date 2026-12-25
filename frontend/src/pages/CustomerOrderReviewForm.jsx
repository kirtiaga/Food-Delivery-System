import { useState } from 'react';
import { createCustomerOrderReview } from '../api.js';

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
            {'☆'.repeat(5 - review.rating)}
          </span>{' '}
          <strong>{review.rating} out of 5</strong>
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
            {[1, 2, 3, 4, 5].map((value) => (
              <label key={value}>
                <input
                  checked={rating === value}
                  name={`order-${orderId}-rating`}
                  onChange={() => setRating(value)}
                  type="radio"
                  value={value}
                />
                <span aria-hidden="true">{value} ★</span>
                <span className="sr-only">{value} stars</span>
              </label>
            ))}
          </div>
        </fieldset>
        <label className="customer-review-comment" htmlFor="customer-review-comment">
          Comment (optional)
          <textarea
            id="customer-review-comment"
            maxLength={1000}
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
