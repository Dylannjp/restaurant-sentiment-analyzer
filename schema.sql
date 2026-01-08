DROP TABLE IF EXISTS Restaurant_Attributes CASCADE;
DROP TABLE IF EXISTS Attributes CASCADE;
DROP TABLE IF EXISTS Restaurant_Categories CASCADE;
DROP TABLE IF EXISTS Categories CASCADE;
DROP TABLE IF EXISTS Restaurants CASCADE;
DROP TABLE IF EXISTS Restaurant_Stores CASCADE;
    
CREATE TABLE Restaurants (
    restaurant_id VARCHAR(255) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    address TEXT,
    latitude DECIMAL(9, 6),
    longitude DECIMAL(9, 6),
    avg_rating DECIMAL(2, 1),
    rating_count INT,
    price_level VARCHAR(50),
    -- price_range 
    website_uri TEXT,
    gmaps_uri TEXT,
    business_status VARCHAR(50),
    primary_type VARCHAR(100),
    phone_number VARCHAR(50),
    summary TEXT,
    avg_sentiment DECIMAL(3, 2),
    sentiment_group VARCHAR(20),
    raw_data JSONB
);

CREATE TABLE Categories (
    category_id SERIAL PRIMARY KEY,
    category_name VARCHAR(100) UNIQUE NOT NULL
);

CREATE TABLE Restaurant_Categories (
    restaurant_id VARCHAR(255) REFERENCES Restaurants(restaurant_id) ON DELETE CASCADE,
    category_id INT REFERENCES Categories(category_id) ON DELETE CASCADE,
    PRIMARY KEY (restaurant_id, category_id) -- A restaurant can only have a category once
);

CREATE TABLE Attributes (
    attribute_id SERIAL PRIMARY KEY,
    attribute_name VARCHAR(100) UNIQUE NOT NULL
);

CREATE TABLE Restaurant_Attributes (
    restaurant_id VARCHAR(255) REFERENCES Restaurants(restaurant_id) ON DELETE CASCADE,
    attribute_id INT REFERENCES Attributes(attribute_id) ON DELETE CASCADE,
    PRIMARY KEY (restaurant_id, attribute_id)
);


CREATE TABLE Restaurant_Scores (
    restaurant_id VARCHAR(255) PRIMARY KEY REFERENCES Restaurants(restaurant_id) ON DELETE CASCADE,
    
    -- weighted score
    food_score DECIMAL(4, 3),
    service_score DECIMAL(4, 3),
    ambience_score DECIMAL(4, 3),
    value_score DECIMAL(4, 3),
    
    -- mentions
    food_count INT,
    service_count INT,
    ambience_count INT,
    value_count INT,
    
    -- preset overall score
    overall_score DECIMAL(4, 3)
);

-- indexes for faster lookups
CREATE INDEX idx_restaurants_primary_type ON Restaurants(primary_type);
CREATE INDEX idx_restaurants_avg_rating ON Restaurants(avg_rating);
CREATE INDEX idx_restaurant_categories_restaurant_id ON Restaurant_Categories(restaurant_id);
CREATE INDEX idx_restaurant_categories_category_id ON Restaurant_Categories(category_id);
CREATE INDEX idx_restaurant_attributes_restaurant_id ON Restaurant_Attributes(restaurant_id);
CREATE INDEX idx_restaurant_attributes_attribute_id ON Restaurant_Attributes(attribute_id);
CREATE INDEX idx_scores_overall ON Restaurant_Scores(overall_score DESC);
CREATE INDEX idx_restaurants_raw_data_gin ON Restaurants USING GIN (raw_data);