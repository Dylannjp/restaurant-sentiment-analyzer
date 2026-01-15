A project I did on my free time, the goal was to make an alternative review system for restaurants and possibly other places in the future. 

What you would typically see in google maps/yelp is a rating system between 0-5 stars. The data I gathered shows that most restaurants have a rating between 3.5 to 4.5 stars. But you don't think of a big difference when you see a restaurant with 3.5 stars compared to 3.6 stars even though it should have been quite significant based on the distribution. There's also the fact that the review encompasses many aspects such as food, service, value, ambience. To someone like me who really only cares about how good the food is, this is not a review system that I really like or benefit from and it pushes me to find other alternatives, such as food bloggers or reviewers.

So I came up with this project in order to possibly make a better system. So what I did is:

1. Scan the Chicagoland area for all restaurants in Chicago using the Google Maps API
2. Get all the information of these restaurants using the Google Maps API
3. Use the Google Maps URL I got from the API and made a scraper to scrape the first 1000 reviews of the restaurant
4. Take the reviews and seperate the contents into sentences
5. Train a model on the sentences so it could identify the sentiment of each sentence for each aspect.
6. Infer the sentiment score of each restaurant based on the reviews.
7. Rank the restaurants based on the sentiment score.
8. Make a dashboard to display the data and analyze the data for insights.

What I'm currently doing / having trouble with:
- Labelling data more accurately so I could train a better model, because it takes a lot of accurate labelled data and that its impossible for me to label hundreds of thousands of sentences and rate them properly -> I think I will use 4 LLMs to do it and take the average/best result between all of them
- Displaying the data neatly so it could be easier to access and utilize. -> Improve the streamlit code I got.


